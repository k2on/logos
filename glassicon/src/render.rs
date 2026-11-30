//! The whole icon: background, groups back to front (glass or plain), the
//! icon's own rim, and the squircle (or circle) cut-out.

use crate::blend::blend;
use crate::glass::Glass;
use crate::image::{lerp, luma, sat, unpremul, Image};
use crate::model::{Appearance, Icon};
use crate::params::Params;
use crate::raster;
use std::collections::HashMap;

/// An `.icon` bundle in memory: `icon.json` and the files in `Assets/`.
#[derive(Default)]
pub struct Bundle {
    pub json: String,
    /// Asset bytes by file name (no directory).
    pub assets: HashMap<String, Vec<u8>>,
}

impl Bundle {
    /// Adds a file by its path in the bundle: `icon.json`, or anything else
    /// as an asset under its file name.
    pub fn add(&mut self, path: &str, bytes: Vec<u8>) -> Result<(), String> {
        let name = path.rsplit(['/', '\\']).next().unwrap_or(path);
        if name == "icon.json" {
            self.json = String::from_utf8(bytes).map_err(|_| "icon.json is not UTF-8")?;
        } else {
            self.assets.insert(name.to_string(), bytes);
        }
        Ok(())
    }

    #[cfg(not(target_arch = "wasm32"))]
    pub fn read(dir: &std::path::Path) -> Result<Bundle, String> {
        let mut b = Bundle::default();
        let json = dir.join("icon.json");
        b.add("icon.json", std::fs::read(&json).map_err(|e| format!("{}: {e}", json.display()))?)?;
        if let Ok(entries) = std::fs::read_dir(dir.join("Assets")) {
            for e in entries.flatten() {
                if e.path().is_file() {
                    let bytes = std::fs::read(e.path()).map_err(|err| format!("{}: {err}", e.path().display()))?;
                    b.add(&e.file_name().to_string_lossy(), bytes)?;
                }
            }
        }
        Ok(b)
    }
}

#[derive(Clone, Debug)]
pub struct Options {
    /// Output width and height in pixels.
    pub size: usize,
    pub appearance: Appearance,
    /// Cut the result to the icon shape (off: the full square canvas).
    pub mask: bool,
    pub params: Params,
}

impl Default for Options {
    fn default() -> Self {
        Options { size: 1024, appearance: Appearance::Light, mask: true, params: Params::default() }
    }
}

pub fn render(bundle: &Bundle, opts: &Options) -> Result<Image, String> {
    let icon = Icon::parse(&bundle.json, opts.appearance)?;
    let n = opts.size.max(16);
    let s = n as f32 / icon.canvas;
    let dark = opts.appearance.dark();

    let mut img = Image::new(n, n);
    if let Some(fill) = &icon.fill {
        for (i, p) in img.px.iter_mut().enumerate() {
            let (u, v) = (((i % n) as f32 + 0.5) / n as f32, ((i / n) as f32 + 0.5) / n as f32);
            *p = fill.at(u, v).px();
        }
    }

    for group in &icon.groups {
        let before = img.clone();
        let glass = Glass { group, params: &opts.params, s, dark };
        // Glass layers become glass (one piece for the group, or one each);
        // the others are drawn over it as they are.
        let mut combined = Image::new(n, n);
        let mut plain = Vec::new();
        for layer in &group.layers {
            let Some(name) = &layer.image else { continue };
            let bytes = bundle.assets.get(name).ok_or_else(|| format!("missing asset {name:?} (layer {:?})", layer.name))?;
            let mut placed = raster::place(bytes, name, n, s, group.position, layer.position)?;
            raster::paint(&mut placed, layer.fill.as_ref(), layer.opacity);
            if !layer.glass {
                plain.push((placed.img, layer.blend));
            } else if group.individual {
                glass.draw(&mut img, &placed.img);
            } else {
                for (d, sp) in combined.px.iter_mut().zip(&placed.img.px) {
                    *d = blend(*d, *sp, layer.blend);
                }
            }
        }
        if !group.individual {
            glass.draw(&mut img, &combined);
        }
        for (layer, mode) in plain {
            for (d, sp) in img.px.iter_mut().zip(&layer.px) {
                *d = blend(*d, *sp, mode);
            }
        }
        if group.opacity < 1.0 {
            for (d, b) in img.px.iter_mut().zip(&before.px) {
                *d = lerp(*b, *d, sat(group.opacity));
            }
        }
    }

    if opts.appearance == Appearance::Tinted {
        for p in img.px.iter_mut() {
            let l = luma(unpremul(*p));
            *p = [l * p[3], l * p[3], l * p[3], p[3]];
        }
    }

    finish(&mut img, &opts.params, icon.circle, opts.mask, s);
    Ok(img)
}

/// The icon's rim light and its shape.
fn finish(img: &mut Image, p: &Params, circle: bool, mask: bool, s: f32) {
    let n = img.w;
    let half = n as f32 / 2.0;
    let e = if circle { 2.0 } else { p.squircle };
    for y in 0..n {
        for x in 0..n {
            let (u, v) = ((x as f32 + 0.5 - half) / half, (y as f32 + 0.5 - half) / half);
            let (au, av) = (u.abs().max(1e-6), v.abs().max(1e-6));
            let f = (au.powf(e) + av.powf(e)).powf(1.0 / e);
            // Gradient of f, for the outward normal and a pixel-true distance.
            let k = f.powf(1.0 - e);
            let (gx, gy) = (k * au.powf(e - 1.0) * u.signum(), k * av.powf(e - 1.0) * v.signum());
            let gl = (gx * gx + gy * gy).sqrt().max(1e-6);
            let depth = (1.0 - f) * half / gl;
            let n_out = [gx / gl, gy / gl];

            let px = img.at(x, y);
            let w = p.icon_rim_width * s;
            let facing = 0.35 + 0.65 * sat(-(n_out[0] * p.light[0] + n_out[1] * p.light[1])).max(sat(n_out[0] * p.light[0] + n_out[1] * p.light[1]));
            let rim = sat(depth / 0.83 + 0.5) * sat((w - depth) / 0.83 + 0.5) * (1.0 - sat(depth / w.max(0.5)));
            let k = sat(rim * facing * p.icon_rim_strength);
            for c in 0..3 {
                px[c] += (px[3] - px[c]) * k;
            }
            if mask {
                let cov = sat(depth + 0.5);
                for c in px.iter_mut() {
                    *c *= cov;
                }
            }
        }
    }
}

/// The image as PNG bytes (8-bit RGBA).
pub fn encode_png(img: &Image) -> Result<Vec<u8>, String> {
    let mut pixmap = resvg::tiny_skia::Pixmap::new(img.w as u32, img.h as u32).ok_or("bad size")?;
    for (d, p) in pixmap.data_mut().chunks_exact_mut(4).zip(&img.px) {
        let a = sat(p[3]);
        for c in 0..3 {
            d[c] = (sat(p[c]).min(a) * 255.0 + 0.5) as u8;
        }
        d[3] = (a * 255.0 + 0.5) as u8;
    }
    pixmap.encode_png().map_err(|e| e.to_string())
}
