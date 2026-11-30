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
            let fill = match (&layer.fill, &icon.light_fill) {
                // Dark: white glass takes the light background's colour.
                (Some(f), Some(light)) if dark && layer.glass && adapts_in_dark(f) => Some(light),
                (f, _) => f.as_ref(),
            };
            raster::paint(&mut placed, fill, layer.opacity);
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

/// In dark, glass whose colour is near-white (barely any chroma) takes the
/// light background's colour, as Icon Composer adapts icons. Tinted glass
/// mostly keeps its colour; Icon Composer's rule for those is not known.
fn adapts_in_dark(f: &crate::color::Fill) -> bool {
    let [_, a, b] = crate::color::oklab(f.average().rgb());
    (a * a + b * b).sqrt() < 0.045
}

/// The icon's rim light and its shape.
fn finish(img: &mut Image, p: &Params, circle: bool, mask: bool, s: f32) {
    let n = img.w;
    let cov = icon_shape(n, circle, p.corner);
    // The shape touches the canvas border: pad it with outside, so the
    // distance to its edge is right there too.
    const PAD: usize = 2;
    let m = n + 2 * PAD;
    let mut padded = vec![0.0; m * m];
    for y in 0..n {
        padded[(y + PAD) * m + PAD..(y + PAD) * m + PAD + n].copy_from_slice(&cov[y * n..y * n + n]);
    }
    let map = crate::sdf::ShapeMap::new(m, m, &padded, 0.0, 0.0);
    let w = (p.icon_rim_width * s).max(0.5);
    let (lx, ly) = (p.light[0], p.light[1]);
    let span = lx.abs() + ly.abs();
    for (i, px) in img.px.iter_mut().enumerate() {
        let depth = map.dist[(i / n + PAD) * m + i % n + PAD];
        // A soft glow inside the icon's edge. Along the light's diagonal it
        // is brightest at the near end, less at the far end, least across.
        let (u, v) = (((i % n) as f32 + 0.5) / n as f32 * 2.0 - 1.0, ((i / n) as f32 + 0.5) / n as f32 * 2.0 - 1.0);
        let along = (u * lx + v * ly) / span;
        let strength = p.icon_rim_strength + p.icon_rim_front * along.max(0.0) + p.icon_rim_back * (-along).max(0.0);
        let fade = 1.0 - sat(depth / w);
        let k = sat(fade * strength);
        for c in 0..3 {
            px[c] += (px[3] - px[c]) * k;
        }
        if mask {
            for c in px.iter_mut() {
                *c *= cov[i];
            }
        }
    }
}

/// Coverage of the icon shape on an n×n canvas: a circle, or a rounded
/// square whose corners ease into the sides with continuous curvature,
/// `corner` × n in radius.
fn icon_shape(n: usize, circle: bool, corner: f32) -> Vec<f32> {
    use resvg::tiny_skia::{FillRule, Mask, PathBuilder, Rect, Transform};
    let size = n as f32;
    let path = if circle {
        PathBuilder::from_circle(size / 2.0, size / 2.0, size / 2.0)
    } else {
        let r = corner * size;
        // One corner as offsets in units of r: x back along the side coming
        // in, y along the side going out.
        const K: [(f32, f32); 10] = [
            (-1.528_665, 0.0),
            (-1.088_493, 0.0), (-0.868_407, 0.0), (-0.669_934, 0.065_496),
            (-0.372_824, 0.162_483), (-0.162_483, 0.372_824), (-0.065_496, 0.669_934),
            (0.0, 0.868_407), (0.0, 1.088_493), (0.0, 1.528_665),
        ];
        let corners = [
            ((size, 0.0), (1.0, 0.0), (0.0, 1.0)),
            ((size, size), (0.0, 1.0), (-1.0, 0.0)),
            ((0.0, size), (-1.0, 0.0), (0.0, -1.0)),
            ((0.0, 0.0), (0.0, -1.0), (1.0, 0.0)),
        ];
        let mut pb = PathBuilder::new();
        for (ci, ((cx, cy), (ix, iy), (ox, oy))) in corners.into_iter().enumerate() {
            let pt = |(a, b): (f32, f32)| (cx + (a * ix + b * ox) * r, cy + (a * iy + b * oy) * r);
            let p0 = pt(K[0]);
            if ci == 0 {
                pb.move_to(p0.0, p0.1);
            } else {
                pb.line_to(p0.0, p0.1);
            }
            for c in K[1..].chunks(3) {
                let (a, b, d) = (pt(c[0]), pt(c[1]), pt(c[2]));
                pb.cubic_to(a.0, a.1, b.0, b.1, d.0, d.1);
            }
        }
        pb.close();
        pb.finish()
    };
    // Drawn at 4× and averaged down: tiny-skia's own antialiasing has only
    // a few levels on near-vertical curves, which shows as notches.
    const SS: usize = 4;
    let big = n * SS;
    let mut mask = Mask::new(big as u32, big as u32).expect("canvas");
    let path = path.unwrap_or_else(|| PathBuilder::from_rect(Rect::from_xywh(0.0, 0.0, size, size).unwrap()));
    mask.fill_path(&path, FillRule::Winding, true, Transform::from_scale(SS as f32, SS as f32));
    let data = mask.data();
    let mut cov = vec![0.0f32; n * n];
    for y in 0..n {
        for x in 0..n {
            let mut sum = 0u32;
            for dy in 0..SS {
                let row = (y * SS + dy) * big + x * SS;
                sum += data[row..row + SS].iter().map(|&v| v as u32).sum::<u32>();
            }
            cov[y * n + x] = sum as f32 / (255 * SS * SS) as f32;
        }
    }
    cov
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
