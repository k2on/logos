//! Every number the renderer chooses itself, in one place. They are the
//! amounts the icon.json settings scale, measured in points on the 1024pt
//! canvas. They are estimates, not Apple's values: calibrate them against
//! reference renders (see README.md), and change them only here.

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
    /// The thin even line all around the edge.
    pub rim_width: f32,
    pub rim_strength: f32,
    /// Light from the top inside the glass, shade toward the bottom.
    pub body_light: f32,
    /// Normals bent toward the centre, 0..1.
    pub ovalize: f32,
    /// The icon's own rim (the "chiclet" edge).
    pub icon_rim_width: f32,
    pub icon_rim_strength: f32,
    /// Corner shape of the square icon: superellipse exponent.
    pub squircle: f32,
}

impl Default for Params {
    fn default() -> Self {
        Params {
            bevel: 48.0,
            refraction: 26.0,
            content_refraction: 6.0,
            dispersion: 0.18,
            frost: 6.0,
            frost_max: 40.0,
            edge_frost: 6.0,
            frost_tint: 0.12,
            translucency: 0.75,
            shadow_offset: 14.0,
            shadow_blur: 18.0,
            key_width: 10.0,
            key_sharpness: 3.0,
            key_strength: 0.75,
            light: [-0.45, -0.89],
            fill_strength: 0.3,
            rim_width: 2.5,
            rim_strength: 0.35,
            body_light: 0.10,
            ovalize: 0.25,
            icon_rim_width: 3.0,
            icon_rim_strength: 0.45,
            squircle: 5.0,
        }
    }
}
