//! glassicon renders Icon Composer `.icon` bundles (Liquid Glass app icons)
//! to images, on the CPU, with no GPU and no system libraries. It is one
//! renderer: the `glassicon` CLI and the WebAssembly module both call
//! [`render`].
//!
//! The look follows a behavioural description of Apple's glass (signed
//! distance and normals per shape, a circular-arc bevel that bends the
//! backdrop, mip-style frosting, colour dispersion, a Gaussian shadow, rim
//! and specular bands). The amounts are estimates kept in [`Params`], to be
//! calibrated against reference renders.

pub mod blend;
pub mod color;
pub mod glass;
pub mod image;
pub mod model;
pub mod params;
pub mod raster;
pub mod render;
pub mod sdf;
#[cfg(target_arch = "wasm32")]
mod wasm;

pub use model::Appearance;
pub use params::Params;
pub use render::{encode_png, render, Bundle, Options};

/// Renders a bundle straight to PNG bytes.
pub fn render_png(bundle: &Bundle, opts: &Options) -> Result<Vec<u8>, String> {
    encode_png(&render(bundle, opts)?)
}
