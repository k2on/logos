//! Every number the renderer chooses itself, in one place. They are the
//! amounts the icon.json settings scale, measured in points on the 1024pt
//! canvas. They are fitted to Apple's own renders (tools/calibrate.py
//! against the reference workflow's ictool output), not Apple's values;
//! change them only here.

#[derive(Clone, Debug)]
pub struct Params {
    /// Depth over which the glass edge bevels from steep to flat.
    pub bevel: f32,
    /// How far the backdrop is displaced at the very edge.
    pub refraction: f32,
    /// Displacement of the glass's own colour at the edge.
    pub content_refraction: f32,
    /// Spread between red and blue, as a fraction of the displacement.
    pub dispersion: f32,
    /// Blur (sigma) of the backdrop through glass with no blur-material set.
    pub frost: f32,
    /// Blur at blur-material 1.
    pub frost_max: f32,
    /// Extra blur at the edge, where the glass bends the most.
    pub edge_frost: f32,
    /// How much the frosted backdrop is lightened (light) or darkened (dark).
    pub frost_tint: f32,
    /// How much of a glass layer's own colour translucency 1 removes.
    pub translucency: f32,
    /// Shadow drop and softness.
    pub shadow_offset: f32,
    pub shadow_blur: f32,
    /// Main (key) highlight: band width, sharpness, strength, light direction.
    pub key_width: f32,
    pub key_sharpness: f32,
    pub key_strength: f32,
    pub light: [f32; 2],
    /// The weaker highlight from the opposite side.
    pub fill_strength: f32,
    /// The bright line all around the edge: its width and how far inside.
    pub rim_width: f32,
    pub rim_offset: f32,
    pub rim_strength: f32,
    /// Light from the top inside the glass, fading out toward the bottom.
    pub body_light: f32,
    /// Normals bent toward the centre, 0..1.
    pub ovalize: f32,
    /// The icon's own rim (the "chiclet" edge).
    pub icon_rim_width: f32,
    pub icon_rim_strength: f32,
    pub icon_rim_front: f32,
    pub icon_rim_back: f32,
    /// Corner radius of the square icon, as a fraction of its size
    /// (measured from Apple's renders: 0.26).
    pub corner: f32,
}

impl Default for Params {
    fn default() -> Self {
        Params {
            bevel: 6.0,
            refraction: 39.0,
            content_refraction: 5.3,
            dispersion: 0.18,
            frost: 3.0,
            frost_max: 40.0,
            edge_frost: 6.0,
            frost_tint: 0.2,
            translucency: 0.31,
            shadow_offset: 3.5,
            shadow_blur: 9.0,
            key_width: 63.0,
            key_sharpness: 3.0,
            key_strength: 0.32,
            light: [-0.707, -0.707],
            fill_strength: 0.02,
            rim_width: 4.7,
            rim_offset: 11.0,
            rim_strength: 0.25,
            body_light: 0.08,
            ovalize: 0.25,
            icon_rim_width: 22.0,
            icon_rim_strength: 0.025,
            icon_rim_front: 0.7,
            icon_rim_back: 0.33,
            corner: 0.26,
        }
    }
}

impl Params {
    /// Sets one amount by name (for calibration: `glassicon --set bevel=40`).
    pub fn set(&mut self, name: &str, value: f32) -> Result<(), String> {
        match name {
            "bevel" => self.bevel = value,
            "refraction" => self.refraction = value,
            "content_refraction" => self.content_refraction = value,
            "dispersion" => self.dispersion = value,
            "frost" => self.frost = value,
            "frost_max" => self.frost_max = value,
            "edge_frost" => self.edge_frost = value,
            "frost_tint" => self.frost_tint = value,
            "translucency" => self.translucency = value,
            "shadow_offset" => self.shadow_offset = value,
            "shadow_blur" => self.shadow_blur = value,
            "key_width" => self.key_width = value,
            "key_sharpness" => self.key_sharpness = value,
            "key_strength" => self.key_strength = value,
            "fill_strength" => self.fill_strength = value,
            "rim_width" => self.rim_width = value,
            "rim_offset" => self.rim_offset = value,
            "rim_strength" => self.rim_strength = value,
            "body_light" => self.body_light = value,
            "ovalize" => self.ovalize = value,
            "icon_rim_width" => self.icon_rim_width = value,
            "icon_rim_strength" => self.icon_rim_strength = value,
            "icon_rim_front" => self.icon_rim_front = value,
            "icon_rim_back" => self.icon_rim_back = value,
            "corner" => self.corner = value,
            "light_x" => self.light[0] = value,
            "light_y" => self.light[1] = value,
            _ => return Err(format!("no parameter {name:?}")),
        }
        Ok(())
    }
}
