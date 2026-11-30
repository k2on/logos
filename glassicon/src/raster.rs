//! Turning a layer's asset into pixels on the canvas: SVGs through resvg,
//! PNG and JPEG by wrapping them in an SVG `<image>`, so there is one path.

use crate::color::Fill;
use crate::image::Image;
use crate::model::Position;
use base64::Engine;
use resvg::{tiny_skia, usvg};

pub struct Placed {
    pub img: Image,
    /// Bounds of the drawn asset on the canvas, in pixels: x, y, w, h.
    pub bounds: (f32, f32, f32, f32),
}

/// Draws `bytes` (an SVG, PNG or JPEG named `name`) centred on a canvas of
/// `size` pixels, `px_per_pt` pixels to a point, moved by the group's and
/// the layer's positions.
pub fn place(
    bytes: &[u8],
    name: &str,
    size: usize,
    px_per_pt: f32,
    group: Position,
    layer: Position,
) -> Result<Placed, String> {
    let svg;
    let data: &[u8] = if is_svg(name, bytes) {
        bytes
    } else {
        svg = wrap_raster(bytes).ok_or_else(|| format!("{name}: not an SVG, PNG or JPEG"))?;
        svg.as_bytes()
    };
    let tree = usvg::Tree::from_data(data, &usvg::Options::default()).map_err(|e| format!("{name}: {e}"))?;
    let (w, h) = (tree.size().width(), tree.size().height());

    let s = group.scale * layer.scale * px_per_pt;
    // The group's position moves and scales everything in it, about the canvas centre.
    let cx = size as f32 / 2.0 + (group.translation.0 + group.scale * layer.translation.0) * px_per_pt;
    let cy = size as f32 / 2.0 + (group.translation.1 + group.scale * layer.translation.1) * px_per_pt;
    let (x0, y0) = (cx - w * s / 2.0, cy - h * s / 2.0);

    // Drawn at 2× and averaged down, for smoother edges than tiny-skia's
    // own antialiasing gives.
    const SS: usize = 2;
    let big = size * SS;
    let k = SS as f32;
    let mut pixmap = tiny_skia::Pixmap::new(big as u32, big as u32).ok_or("bad canvas size")?;
    resvg::render(&tree, tiny_skia::Transform::from_row(s * k, 0.0, 0.0, s * k, x0 * k, y0 * k), &mut pixmap.as_mut());

    let data = pixmap.data();
    let mut img = Image::new(size, size);
    let norm = 1.0 / (255.0 * (SS * SS) as f32);
    for y in 0..size {
        for x in 0..size {
            let mut sum = [0u32; 4];
            for dy in 0..SS {
                for dx in 0..SS {
                    let i = ((y * SS + dy) * big + x * SS + dx) * 4;
                    for c in 0..4 {
                        sum[c] += data[i + c] as u32;
                    }
                }
            }
            *img.at(x, y) = sum.map(|v| v as f32 * norm);
        }
    }
    Ok(Placed { img, bounds: (x0, y0, w * s, h * s) })
}

/// Replaces the colour of `p` with `fill` (keeping its alpha) and applies `opacity`.
pub fn paint(p: &mut Placed, fill: Option<&Fill>, opacity: f32) {
    let (bx, by, bw, bh) = p.bounds;
    let w = p.img.w;
    for (i, px) in p.img.px.iter_mut().enumerate() {
        let a = px[3] * opacity;
        if let Some(f) = fill {
            let (x, y) = ((i % w) as f32 + 0.5, (i / w) as f32 + 0.5);
            let c = f.at((x - bx) / bw.max(1e-3), (y - by) / bh.max(1e-3));
            let a = a * c.a;
            *px = [c.r * a, c.g * a, c.b * a, a];
        } else {
            *px = crate::image::scale(*px, opacity);
        }
    }
}

fn is_svg(name: &str, bytes: &[u8]) -> bool {
    name.to_ascii_lowercase().ends_with(".svg")
        || bytes[..bytes.len().min(1024)].windows(4).any(|w| w == b"<svg")
}

fn wrap_raster(bytes: &[u8]) -> Option<String> {
    let (mime, w, h) = png_size(bytes).map(|(w, h)| ("image/png", w, h)).or_else(|| jpeg_size(bytes).map(|(w, h)| ("image/jpeg", w, h)))?;
    let b64 = base64::engine::general_purpose::STANDARD.encode(bytes);
    Some(format!(
        r#"<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}"><image width="{w}" height="{h}" href="data:{mime};base64,{b64}"/></svg>"#
    ))
}

fn png_size(b: &[u8]) -> Option<(u32, u32)> {
    if b.len() < 24 || &b[..8] != b"\x89PNG\r\n\x1a\n" {
        return None;
    }
    let be = |i: usize| u32::from_be_bytes([b[i], b[i + 1], b[i + 2], b[i + 3]]);
    Some((be(16), be(20)))
}

fn jpeg_size(b: &[u8]) -> Option<(u32, u32)> {
    if b.len() < 4 || b[0] != 0xFF || b[1] != 0xD8 {
        return None;
    }
    let mut i = 2;
    while i + 9 < b.len() {
        if b[i] != 0xFF {
            i += 1;
            continue;
        }
        let marker = b[i + 1];
        let len = u16::from_be_bytes([b[i + 2], b[i + 3]]) as usize;
        // SOF0..SOF15, except DHT (C4), JPG (C8) and DAC (CC).
        if (0xC0..=0xCF).contains(&marker) && ![0xC4, 0xC8, 0xCC].contains(&marker) {
            let h = u16::from_be_bytes([b[i + 5], b[i + 6]]) as u32;
            let w = u16::from_be_bytes([b[i + 7], b[i + 8]]) as u32;
            return Some((w, h));
        }
        i += 2 + len;
    }
    None
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn places_an_svg_at_the_centre() {
        let svg = br#"<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><rect width="100" height="100" fill="red"/></svg>"#;
        let p = place(svg, "a.svg", 200, 1.0, Position::default(), Position::default()).unwrap();
        assert!(p.img.get(100, 100)[3] > 0.99);
        assert!(p.img.get(100, 100)[0] > 0.99);
        assert_eq!(p.img.get(20, 20)[3], 0.0);
        assert_eq!(p.bounds, (50.0, 50.0, 100.0, 100.0));
    }

    #[test]
    fn moves_and_scales() {
        let svg = br#"<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect width="10" height="10"/></svg>"#;
        let pos = Position { scale: 2.0, translation: (30.0, -20.0) };
        let p = place(svg, "a.svg", 100, 1.0, Position::default(), pos).unwrap();
        assert_eq!(p.bounds, (70.0, 20.0, 20.0, 20.0));
    }

    #[test]
    fn reads_raster_sizes() {
        let mut png = b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR".to_vec();
        png.extend_from_slice(&7u32.to_be_bytes());
        png.extend_from_slice(&9u32.to_be_bytes());
        assert_eq!(png_size(&png), Some((7, 9)));
        let jpg = [0xFF, 0xD8, 0xFF, 0xC0, 0x00, 0x11, 0x08, 0x00, 0x20, 0x00, 0x40, 0, 0, 0];
        assert_eq!(jpeg_size(&jpg), Some((64, 32)));
    }
}
