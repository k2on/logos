//! Icon Composer colour strings (`display-p3:r,g,b,a`, `srgb:…`,
//! `extended-gray:w,a`, `system-blue`, …) and fills.

use serde_json::Value;

/// An sRGB-encoded colour with straight alpha.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Rgba {
    pub r: f32,
    pub g: f32,
    pub b: f32,
    pub a: f32,
}

impl Rgba {
    pub const fn new(r: f32, g: f32, b: f32, a: f32) -> Self {
        Rgba { r, g, b, a }
    }

    pub fn rgb(self) -> [f32; 3] {
        [self.r, self.g, self.b]
    }

    /// Premultiplied pixel.
    pub fn px(self) -> [f32; 4] {
        [self.r * self.a, self.g * self.a, self.b * self.a, self.a]
    }

    pub fn mix(self, o: Rgba, t: f32) -> Rgba {
        Rgba::new(
            self.r + (o.r - self.r) * t,
            self.g + (o.g - self.g) * t,
            self.b + (o.b - self.b) * t,
            self.a + (o.a - self.a) * t,
        )
    }

    pub fn parse(s: &str) -> Option<Rgba> {
        let s = s.trim();
        if let Some(c) = system_color(s) {
            return Some(c);
        }
        let (space, comps) = s.split_once(':')?;
        let v: Vec<f32> = comps.split(',').filter_map(|c| c.trim().parse().ok()).collect();
        match space {
            "srgb" | "extended-srgb" if v.len() >= 3 => {
                Some(Rgba::new(v[0], v[1], v[2], *v.get(3).unwrap_or(&1.0)).clamped())
            }
            "display-p3" | "extended-display-p3" if v.len() >= 3 => {
                let [r, g, b] = p3_to_srgb([v[0], v[1], v[2]]);
                Some(Rgba::new(r, g, b, *v.get(3).unwrap_or(&1.0)).clamped())
            }
            "gray" | "extended-gray" if !v.is_empty() => {
                Some(Rgba::new(v[0], v[0], v[0], *v.get(1).unwrap_or(&1.0)).clamped())
            }
            _ => None,
        }
    }

    fn clamped(self) -> Rgba {
        Rgba::new(self.r.clamp(0.0, 1.0), self.g.clamp(0.0, 1.0), self.b.clamp(0.0, 1.0), self.a.clamp(0.0, 1.0))
    }
}

fn to_linear(c: f32) -> f32 {
    if c <= 0.04045 { c / 12.92 } else { ((c + 0.055) / 1.055).powf(2.4) }
}

fn to_srgb(c: f32) -> f32 {
    let c = c.clamp(0.0, 1.0);
    if c <= 0.0031308 { c * 12.92 } else { 1.055 * c.powf(1.0 / 2.4) - 0.055 }
}

/// sRGB-encoded colour to OKLab.
pub fn oklab(c: [f32; 3]) -> [f32; 3] {
    let [r, g, b] = c.map(to_linear);
    let l = (0.412_221_47 * r + 0.536_332_54 * g + 0.051_445_99 * b).cbrt();
    let m = (0.211_903_5 * r + 0.680_699_5 * g + 0.107_396_96 * b).cbrt();
    let s = (0.088_302_46 * r + 0.281_718_84 * g + 0.629_978_7 * b).cbrt();
    [
        0.210_454_26 * l + 0.793_617_8 * m - 0.004_072_047 * s,
        1.977_998_5 * l - 2.428_592_2 * m + 0.450_593_7 * s,
        0.025_904_037 * l + 0.782_771_77 * m - 0.808_675_77 * s,
    ]
}

/// OKLab to an sRGB-encoded colour (clipped to the gamut).
pub fn from_oklab([l, a, b]: [f32; 3]) -> [f32; 3] {
    let l_ = (l + 0.396_337_78 * a + 0.215_803_76 * b).powi(3);
    let m_ = (l - 0.105_561_346 * a - 0.063_854_17 * b).powi(3);
    let s_ = (l - 0.089_484_18 * a - 1.291_485_5 * b).powi(3);
    [
        to_srgb(4.076_741_7 * l_ - 3.307_711_6 * m_ + 0.230_969_94 * s_),
        to_srgb(-1.268_438 * l_ + 2.609_757_4 * m_ - 0.341_319_38 * s_),
        to_srgb(-0.004_196_086_3 * l_ - 0.703_418_6 * m_ + 1.707_614_7 * s_),
    ]
}

/// Display P3 (sRGB transfer curve) to sRGB, through linear light.
fn p3_to_srgb(c: [f32; 3]) -> [f32; 3] {
    let [r, g, b] = c.map(to_linear);
    [
        to_srgb(1.224_940 * r - 0.224_940 * g),
        to_srgb(-0.042_057 * r + 1.042_057 * g),
        to_srgb(-0.019_638 * r - 0.078_636 * g + 1.098_274 * b),
    ]
}

/// iOS system colours (light appearance), as sRGB.
fn system_color(name: &str) -> Option<Rgba> {
    let (r, g, b) = match name {
        "system-red" => (255, 59, 48),
        "system-orange" => (255, 149, 0),
        "system-yellow" => (255, 204, 0),
        "system-green" => (52, 199, 89),
        "system-mint" => (0, 199, 190),
        "system-teal" => (48, 176, 199),
        "system-cyan" => (50, 173, 230),
        "system-blue" => (0, 122, 255),
        "system-indigo" => (88, 86, 214),
        "system-purple" => (175, 82, 222),
        "system-pink" => (255, 45, 85),
        "system-brown" => (162, 132, 94),
        "system-gray" => (142, 142, 147),
        _ => return None,
    };
    Some(Rgba::new(r as f32 / 255.0, g as f32 / 255.0, b as f32 / 255.0, 1.0))
}

/// A layer's or the background's fill.
#[derive(Clone, Debug, PartialEq)]
pub enum Fill {
    Solid(Rgba),
    /// Two colours along `start` → `stop`, in unit coordinates of the area filled.
    Linear { from: Rgba, to: Rgba, start: (f32, f32), stop: (f32, f32) },
    /// Icon Composer's automatic gradient: the colour, lighter toward the
    /// top. Measured from its renders: OKLab lightness is lifted toward
    /// white by 28% of the headroom at the top edge, and chroma lowered by
    /// 14%, both less linearly down to none at 70% of the height.
    Automatic(Rgba),
}

impl Fill {
    /// Parses a `fill` value. `None` means no fill (keep the artwork's own colours).
    pub fn parse(v: &Value, dark: bool) -> Option<Fill> {
        let top_down = |from, to| Fill::Linear { from, to, start: (0.5, 0.0), stop: (0.5, 1.0) };
        match v {
            Value::String(s) => match s.as_str() {
                "automatic" | "system-light" if !dark => {
                    Some(top_down(Rgba::new(1.0, 1.0, 1.0, 1.0), Rgba::new(0.89, 0.89, 0.91, 1.0)))
                }
                "automatic" | "system-light" | "system-dark" => {
                    Some(top_down(Rgba::new(0.20, 0.20, 0.20, 1.0), Rgba::new(0.075, 0.075, 0.075, 1.0)))
                }
                _ => None,
            },
            Value::Object(o) => {
                if let Some(c) = o.get("solid").and_then(Value::as_str).and_then(Rgba::parse) {
                    return Some(Fill::Solid(c));
                }
                if let Some(c) = o.get("automatic-gradient").and_then(Value::as_str).and_then(Rgba::parse) {
                    return Some(Fill::Automatic(c));
                }
                if let Some(Value::Array(cs)) = o.get("linear-gradient") {
                    let cs: Vec<Rgba> = cs.iter().filter_map(Value::as_str).filter_map(Rgba::parse).collect();
                    if cs.len() >= 2 {
                        let pt = |k: &str, d: (f32, f32)| {
                            o.get("orientation")
                                .and_then(|or| or.get(k))
                                .map(|p| {
                                    let f = |a: &str, d: f32| p.get(a).and_then(Value::as_f64).map(|x| x as f32).unwrap_or(d);
                                    (f("x", d.0), f("y", d.1))
                                })
                                .unwrap_or(d)
                        };
                        return Some(Fill::Linear {
                            from: cs[0],
                            to: cs[cs.len() - 1],
                            start: pt("start", (0.5, 0.0)),
                            stop: pt("stop", (0.5, 1.0)),
                        });
                    }
                }
                None
            }
            _ => None,
        }
    }

    /// The colour at unit coordinates `(u, v)` of the area filled.
    pub fn at(&self, u: f32, v: f32) -> Rgba {
        match *self {
            Fill::Solid(c) => c,
            Fill::Automatic(c) => {
                let t = (1.0 - v / 0.70).clamp(0.0, 1.0);
                let [l, a, b] = oklab(c.rgb());
                let k = 1.0 - 0.14 * t;
                let [r, g, bb] = from_oklab([l + 0.28 * (1.0 - l) * t, a * k, b * k]);
                Rgba::new(r, g, bb, c.a)
            }
            Fill::Linear { from, to, start, stop } => {
                let (dx, dy) = (stop.0 - start.0, stop.1 - start.1);
                let len2 = dx * dx + dy * dy;
                let t = if len2 < 1e-9 { 0.0 } else { ((u - start.0) * dx + (v - start.1) * dy) / len2 };
                from.mix(to, t.clamp(0.0, 1.0))
            }
        }
    }

    /// The average colour (for shadows tinted by the layer colour).
    pub fn average(&self) -> Rgba {
        match *self {
            Fill::Solid(c) | Fill::Automatic(c) => c,
            Fill::Linear { from, to, .. } => from.mix(to, 0.5),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn parses_colour_strings() {
        assert_eq!(Rgba::parse("srgb:1.00000,0.00000,0.00000,1.00000"), Some(Rgba::new(1.0, 0.0, 0.0, 1.0)));
        assert_eq!(Rgba::parse("extended-gray:0.50000,0.25000"), Some(Rgba::new(0.5, 0.5, 0.5, 0.25)));
        let p3 = Rgba::parse("display-p3:1.00000,0.00000,0.00000,1.00000").unwrap();
        // P3 red is outside sRGB: it clips to full red.
        assert!(p3.r > 0.99 && p3.g < 0.01);
        let p3_grey = Rgba::parse("display-p3:0.5,0.5,0.5,1").unwrap();
        assert!((p3_grey.r - 0.5).abs() < 0.01 && (p3_grey.b - 0.5).abs() < 0.01);
        assert!(Rgba::parse("system-blue").is_some());
        assert_eq!(Rgba::parse("nonsense"), None);
    }

    #[test]
    fn parses_fills() {
        let solid = Fill::parse(&json!({"solid": "srgb:0,0,1,1"}), false).unwrap();
        assert_eq!(solid.at(0.3, 0.3), Rgba::new(0.0, 0.0, 1.0, 1.0));
        let grad = Fill::parse(
            &json!({"linear-gradient": ["srgb:0,0,0,1", "srgb:1,1,1,1"],
                    "orientation": {"start": {"x": 0, "y": 0}, "stop": {"x": 1, "y": 0}}}),
            false,
        )
        .unwrap();
        assert!((grad.at(0.5, 0.9).r - 0.5).abs() < 1e-5);
        assert!(Fill::parse(&json!("system-dark"), true).is_some());
        assert!(Fill::parse(&json!("none"), false).is_none());
        // Automatic: lighter at the top, the colour itself from 70% down.
        let auto = Fill::parse(&json!({"automatic-gradient": "srgb:0.5,0.2,0.2,1"}), false).unwrap();
        assert!(auto.at(0.5, 0.0).g > 0.3);
        let low = auto.at(0.5, 0.9);
        assert!((low.r - 0.5).abs() < 0.01 && (low.g - 0.2).abs() < 0.01);
    }
}
