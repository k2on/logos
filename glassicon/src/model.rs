//! `icon.json`, resolved for one appearance. Every key `k` can instead come as
//! `k-specializations`: a list of `{ "appearance"?: …, "idiom"?: …, "value": … }`,
//! where the entry without an appearance is the default.

use crate::color::Fill;
use serde_json::{Map, Value};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Appearance {
    Light,
    Dark,
    Tinted,
}

impl Appearance {
    pub fn parse(s: &str) -> Option<Appearance> {
        match s {
            "light" => Some(Appearance::Light),
            "dark" => Some(Appearance::Dark),
            "tinted" => Some(Appearance::Tinted),
            _ => None,
        }
    }

    fn key(self) -> &'static str {
        match self {
            Appearance::Light => "light",
            Appearance::Dark => "dark",
            Appearance::Tinted => "tinted",
        }
    }

    pub fn dark(self) -> bool {
        self != Appearance::Light
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Blend {
    Normal,
    Multiply,
    Screen,
    Overlay,
    Darken,
    Lighten,
    ColorDodge,
    ColorBurn,
    SoftLight,
    HardLight,
    PlusDarker,
    PlusLighter,
}

impl Blend {
    fn parse(s: &str) -> Blend {
        match s {
            "multiply" => Blend::Multiply,
            "screen" => Blend::Screen,
            "overlay" => Blend::Overlay,
            "darken" => Blend::Darken,
            "lighten" => Blend::Lighten,
            "color-dodge" => Blend::ColorDodge,
            "color-burn" => Blend::ColorBurn,
            "soft-light" => Blend::SoftLight,
            "hard-light" => Blend::HardLight,
            "plus-darker" => Blend::PlusDarker,
            "plus-lighter" => Blend::PlusLighter,
            _ => Blend::Normal,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Position {
    pub scale: f32,
    /// Points from the canvas centre; x to the right, y down.
    pub translation: (f32, f32),
}

impl Default for Position {
    fn default() -> Self {
        Position { scale: 1.0, translation: (0.0, 0.0) }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ShadowKind {
    None,
    Neutral,
    LayerColor,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Shadow {
    pub kind: ShadowKind,
    pub opacity: f32,
}

#[derive(Clone, Debug)]
pub struct Layer {
    pub name: String,
    pub image: Option<String>,
    pub fill: Option<Fill>,
    pub opacity: f32,
    pub blend: Blend,
    pub glass: bool,
    pub position: Position,
}

#[derive(Clone, Debug)]
pub struct Group {
    pub name: String,
    /// Back to front.
    pub layers: Vec<Layer>,
    pub opacity: f32,
    pub blend: Blend,
    pub position: Position,
    /// Each layer is its own piece of glass, instead of the group as one.
    pub individual: bool,
    pub specular: bool,
    /// Frosting, 0..1; `None` is the default amount.
    pub blur: Option<f32>,
    /// How see-through the glass layers' colour is, 0..1, when enabled.
    pub translucency: Option<f32>,
    pub shadow: Shadow,
}

#[derive(Clone, Debug)]
pub struct Icon {
    pub fill: Option<Fill>,
    /// The background in the light appearance: in dark, white glass takes
    /// this colour, the way Icon Composer adapts icons to dark.
    pub light_fill: Option<Fill>,
    /// Back to front.
    pub groups: Vec<Group>,
    pub canvas: f32,
    pub circle: bool,
}

/// One object of the document, read for one appearance.
struct View<'a> {
    obj: &'a Map<String, Value>,
    appearance: Appearance,
}

impl<'a> View<'a> {
    /// The value for `key`; JSON `null` and absent keys are both `None`.
    fn get(&self, key: &str) -> Option<&'a Value> {
        if let Some(Value::Array(specs)) = self.obj.get(&format!("{key}-specializations")) {
            let pick = |want: Option<&str>| {
                specs.iter().find(|e| {
                    e.get("appearance").and_then(Value::as_str) == want && e.get("idiom").is_none()
                })
            };
            let entry = pick(Some(self.appearance.key())).or_else(|| pick(None));
            if let Some(e) = entry {
                return e.get("value").filter(|v| !v.is_null());
            }
        }
        self.obj.get(key).filter(|v| !v.is_null())
    }

    fn f32(&self, key: &str) -> Option<f32> {
        self.get(key).and_then(Value::as_f64).map(|x| x as f32)
    }

    fn bool(&self, key: &str, default: bool) -> bool {
        match self.get(key) {
            Some(Value::Bool(b)) => *b,
            Some(Value::String(s)) => s != "none" && s != "false",
            _ => default,
        }
    }

    fn str(&self, key: &str) -> Option<&'a str> {
        self.get(key).and_then(Value::as_str)
    }

    fn position(&self) -> Position {
        let Some(p) = self.get("position") else { return Position::default() };
        let scale = p.get("scale").and_then(Value::as_f64).unwrap_or(1.0) as f32;
        let t = p.get("translation-in-points").and_then(Value::as_array);
        let c = |i: usize| t.and_then(|t| t.get(i)).and_then(Value::as_f64).unwrap_or(0.0) as f32;
        Position { scale, translation: (c(0), c(1)) }
    }
}

impl Icon {
    pub fn parse(json: &str, appearance: Appearance) -> Result<Icon, String> {
        let root: Value = serde_json::from_str(json).map_err(|e| format!("icon.json: {e}"))?;
        let root = root.as_object().ok_or("icon.json: not an object")?;
        let doc = View { obj: root, appearance };
        let dark = appearance.dark();

        let background = |doc: &View| match doc.get("fill") {
            Some(v) => Fill::parse(v, doc.appearance.dark()),
            None => Fill::parse(&Value::String("automatic".into()), doc.appearance.dark()),
        };
        let fill = background(&doc);
        let light_fill = root
            .get("fill")
            .and_then(|_| background(&View { obj: root, appearance: Appearance::Light }));

        let canvas = root
            .get("canvas-size")
            .and_then(|c| c.as_array().and_then(|a| a.first()).or(Some(c)))
            .and_then(Value::as_f64)
            .map(|x| x as f32)
            .unwrap_or(1024.0);

        let circle = root
            .get("supported-platforms")
            .map(|p| p.get("squares").is_none() && p.get("circles").is_some())
            .unwrap_or(false);

        let mut groups = Vec::new();
        for g in root.get("groups").and_then(Value::as_array).into_iter().flatten() {
            let Some(obj) = g.as_object() else { continue };
            let gv = View { obj, appearance };
            if gv.bool("hidden", false) {
                continue;
            }
            let mut layers = Vec::new();
            for l in obj.get("layers").and_then(Value::as_array).into_iter().flatten() {
                let Some(obj) = l.as_object() else { continue };
                let lv = View { obj, appearance };
                if lv.bool("hidden", false) {
                    continue;
                }
                layers.push(Layer {
                    name: lv.str("name").unwrap_or_default().to_string(),
                    image: lv.str("image-name").map(str::to_string),
                    fill: lv.get("fill").and_then(|f| Fill::parse(f, dark)),
                    opacity: lv.f32("opacity").unwrap_or(1.0),
                    blend: Blend::parse(lv.str("blend-mode").unwrap_or("normal")),
                    glass: lv.bool("glass", true),
                    position: lv.position(),
                });
            }
            // The document lists front first; we draw back to front.
            layers.reverse();

            let translucency = gv.get("translucency").and_then(|t| {
                let on = t.get("enabled").and_then(Value::as_bool).unwrap_or(true);
                let v = t.get("value").and_then(Value::as_f64).unwrap_or(0.5) as f32;
                on.then_some(v)
            });
            let shadow = gv
                .get("shadow")
                .map(|s| Shadow {
                    kind: match s.get("kind").and_then(Value::as_str) {
                        Some("none") => ShadowKind::None,
                        Some("layer-color") => ShadowKind::LayerColor,
                        _ => ShadowKind::Neutral,
                    },
                    opacity: s.get("opacity").and_then(Value::as_f64).unwrap_or(0.5) as f32,
                })
                .unwrap_or(Shadow { kind: ShadowKind::Neutral, opacity: 0.5 });

            groups.push(Group {
                name: gv.str("name").unwrap_or_default().to_string(),
                layers,
                opacity: gv.f32("opacity").unwrap_or(1.0),
                blend: Blend::parse(gv.str("blend-mode").unwrap_or("normal")),
                position: gv.position(),
                individual: gv.str("lighting") == Some("individual"),
                specular: gv.bool("specular", true),
                blur: gv.f32("blur-material"),
                translucency: if gv.get("translucency").is_some() { translucency } else { Some(0.5) },
                shadow,
            });
        }
        groups.reverse();

        Ok(Icon { fill, light_fill, groups, canvas, circle })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const DOC: &str = r#"{
      "fill-specializations": [
        { "value": { "solid": "srgb:1,0,0,1" } },
        { "appearance": "dark", "value": "system-dark" }
      ],
      "groups": [
        { "name": "front", "layers": [ { "image-name": "a.svg", "glass": false } ],
          "blur-material-specializations": [ { "value": null }, { "appearance": "dark", "value": 0.4 } ],
          "shadow": { "kind": "layer-color", "opacity": 0.7 } },
        { "name": "back", "hidden-specializations": [ { "appearance": "tinted", "value": true } ],
          "layers": [ { "image-name": "b.svg", "position": { "scale": 2, "translation-in-points": [10, -5] } } ],
          "translucency": { "enabled": false, "value": 0.3 }, "lighting": "individual", "specular": false }
      ],
      "supported-platforms": { "circles": ["watchOS"], "squares": "shared" }
    }"#;

    #[test]
    fn resolves_specializations() {
        let light = Icon::parse(DOC, Appearance::Light).unwrap();
        assert_eq!(light.groups.len(), 2);
        // Back to front.
        assert_eq!(light.groups[0].name, "back");
        assert_eq!(light.groups[1].name, "front");
        assert_eq!(light.groups[1].blur, None);
        assert!(!light.circle);
        assert_eq!(light.fill, Some(Fill::Solid(crate::color::Rgba::new(1.0, 0.0, 0.0, 1.0))));

        let dark = Icon::parse(DOC, Appearance::Dark).unwrap();
        assert_eq!(dark.groups[1].blur, Some(0.4));
        assert!(matches!(dark.fill, Some(Fill::Linear { .. })));

        let tinted = Icon::parse(DOC, Appearance::Tinted).unwrap();
        assert_eq!(tinted.groups.len(), 1);
    }

    #[test]
    fn reads_group_and_layer_settings() {
        let icon = Icon::parse(DOC, Appearance::Light).unwrap();
        let back = &icon.groups[0];
        assert!(back.individual && !back.specular);
        assert_eq!(back.translucency, None);
        assert_eq!(back.layers[0].position, Position { scale: 2.0, translation: (10.0, -5.0) });
        assert!(back.layers[0].glass);
        let front = &icon.groups[1];
        assert_eq!(front.shadow, Shadow { kind: ShadowKind::LayerColor, opacity: 0.7 });
        assert!(!front.layers[0].glass);
        assert_eq!(front.translucency, Some(0.5));
    }
}
