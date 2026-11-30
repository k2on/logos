//! One piece of glass over a backdrop: its shadow, the refracted and frosted
//! backdrop seen through it, its own colour, and the light on its edge.

use crate::color::Rgba;
use crate::image::{lerp, over, sat, scale, unpremul, BlurStack, Image, Px};
use crate::model::{Group, ShadowKind};
use crate::params::Params;
use crate::sdf::ShapeMap;

pub struct Glass<'a> {
    pub group: &'a Group,
    pub params: &'a Params,
    /// Pixels per point.
    pub s: f32,
    pub dark: bool,
}

impl Glass<'_> {
    /// Draws `content` (the glass layers' pixels) as glass onto `backdrop`.
    pub fn draw(&self, backdrop: &mut Image, content: &Image) {
        let (w, h) = (backdrop.w, backdrop.h);
        let p = self.params;
        let s = self.s;
        let alpha: Vec<f32> = content.px.iter().map(|c| c[3]).collect();
        if alpha.iter().all(|&a| a <= 0.0) {
            return;
        }
        let map = ShapeMap::new(w, h, &alpha, 1.5 * s.max(0.5), p.ovalize);

        self.shadow(backdrop, content, &map);

        let frost = self.group.blur.map(|m| m * p.frost_max).unwrap_or(p.frost) * s;
        let edge_frost = p.edge_frost * s;
        let stack = BlurStack::new(backdrop, 1.0 * s, frost + edge_frost);
        let bevel = (p.bevel * s).max(1.0);
        let see_through = self.group.translucency.map(|t| t * p.translucency).unwrap_or(0.0);
        let tint = if self.dark { [0.0, 0.0, 0.0, 1.0] } else { [1.0, 1.0, 1.0, 1.0] };
        let bbox = bounds(&alpha, w, h);

        for y in 0..h {
            for x in 0..w {
                let i = y * w + x;
                let cov = alpha[i];
                if cov <= 0.0 {
                    continue;
                }
                let (px, py) = (x as f32 + 0.5, y as f32 + 0.5);
                let depth = map.dist[i].max(0.0);
                let n = map.normal[i];

                // The edge bevels like a quarter circle: steepest (most bending) at
                // the rim, flat from `bevel` inward.
                let t = sat(depth / bevel);
                let bend = 1.0 - (t * (2.0 - t)).sqrt();

                // The backdrop, pulled in from outside the edge, frosted, with red
                // and blue split slightly apart along the normal.
                let amt = p.refraction * s * bend;
                let (qx, qy) = (px + n[0] * amt, py + n[1] * amt);
                let spread = amt * p.dispersion;
                let sigma = frost + edge_frost * bend;
                let r = stack.sample(qx + n[0] * spread, qy + n[1] * spread, sigma);
                let g = stack.sample(qx, qy, sigma);
                let b = stack.sample(qx - n[0] * spread, qy - n[1] * spread, sigma);
                let mut seen: Px = [r[0], g[1], b[2], g[3]];
                seen = lerp(seen, scale(tint, seen[3]), p.frost_tint);

                // The glass's own colour, bent a little at the edge too, and
                // partly see-through.
                let camt = p.content_refraction * s * bend;
                let own = content.sample(px + n[0] * camt, py + n[1] * camt);
                // Clear at the top, more of the backdrop showing toward the bottom.
                let v = sat((py - bbox.1) / (bbox.3 - bbox.1).max(1.0));
                let opacity = 1.0 - see_through * (p.translucency_top + (1.0 - p.translucency_top) * v);
                let own = scale(unpremul_px(own), opacity);
                let mut body = over(own, seen);

                // Light: brighter at the top of the piece.
                // (Only lightening: Apple's glass doesn't grey toward the bottom.)
                let lift = p.body_light * (1.0 - v);
                body = shade(body, lift);

                if self.group.specular {
                    let key = highlight(depth, n, p.light, p.key_width * s, p.key_sharpness);
                    let fill = highlight(depth, n, [-p.light[0], -p.light[1]], p.key_width * s * 0.6, p.key_sharpness);
                    body = lighten(body, key * p.key_strength + fill * p.fill_strength);
                }
                // A crisp bright line just inside the edge, all the way round,
                // strongest where the edge faces toward or away from the light.
                let facing = 0.55 + 0.45 * (n[0] * p.light[0] + n[1] * p.light[1]).abs();
                let rim = line(depth, p.rim_offset * s, (p.rim_width * s).max(0.6)) * facing;
                body = lighten(body, rim * p.rim_strength);

                let under = backdrop.get(x, y);
                *backdrop.at(x, y) = lerp(under, body, cov);
            }
        }
    }

    /// The shadow under the glass: the shape, dropped, with a Gaussian edge,
    /// mostly hidden where the glass covers it.
    fn shadow(&self, backdrop: &mut Image, content: &Image, map: &ShapeMap) {
        let sh = self.group.shadow;
        if sh.kind == ShadowKind::None || sh.opacity <= 0.0 {
            return;
        }
        let colour = match sh.kind {
            ShadowKind::LayerColor => {
                let c = average(content);
                Rgba::new(c[0] * 0.45, c[1] * 0.45, c[2] * 0.45, 1.0)
            }
            _ => Rgba::new(0.0, 0.0, 0.0, 1.0),
        };
        let p = self.params;
        let off = (p.shadow_offset * self.s).round() as isize;
        let sigma = (p.shadow_blur * self.s).max(0.5);
        let (w, h) = (backdrop.w, backdrop.h);
        for y in 0..h {
            for x in 0..w {
                let d = map.d(x as isize, y as isize - off);
                let a = sh.opacity * p.shadow_strength * normal_cdf(d / sigma) * (1.0 - 0.85 * map.coverage(y * w + x));
                if a > 1e-4 {
                    let under = backdrop.get(x, y);
                    *backdrop.at(x, y) = over(scale(colour.px(), a), under);
                }
            }
        }
    }
}

/// A highlight band along the edge, bright where the edge faces `light`.
fn highlight(depth: f32, n: [f32; 2], light: [f32; 2], width: f32, sharpness: f32) -> f32 {
    let falloff = 1.0 - sat(depth / width.max(0.5));
    let a = sat(n[0] * light[0] + n[1] * light[1]) * falloff;
    band(depth, width) * a / (1.0 + (1.0 - a) * sharpness)
}

/// A soft line `width` wide centred `at` pixels inside the edge.
fn line(depth: f32, at: f32, width: f32) -> f32 {
    let x = (depth - at) / width;
    (-x * x).exp()
}

/// 1 between the edge and `width` inside it, antialiased.
fn band(depth: f32, width: f32) -> f32 {
    sat(depth / 0.83 + 0.5) * sat((width - depth) / 0.83 + 0.5)
}

/// Screens white over `p` by `k`.
fn lighten(p: Px, k: f32) -> Px {
    let k = sat(k);
    [p[0] + (p[3] - p[0]) * k, p[1] + (p[3] - p[1]) * k, p[2] + (p[3] - p[2]) * k, p[3]]
}

/// Brightens (k > 0, keeping the colour's saturation) or darkens (k < 0).
fn shade(p: Px, k: f32) -> Px {
    if k >= 0.0 {
        let f = 1.0 + k;
        [(p[0] * f).min(p[3]), (p[1] * f).min(p[3]), (p[2] * f).min(p[3]), p[3]]
    } else {
        let f = 1.0 + k;
        [p[0] * f, p[1] * f, p[2] * f, p[3]]
    }
}

fn unpremul_px(p: Px) -> Px {
    let c = unpremul(p);
    // Keep the colour, take full alpha where there is any (the shape's edge
    // antialiasing is applied once, by coverage, in `draw`).
    let a = if p[3] > 1e-3 { 1.0 } else { 0.0 };
    [c[0] * a, c[1] * a, c[2] * a, a]
}

fn average(img: &Image) -> [f32; 3] {
    let (mut sum, mut n) = ([0.0f64; 3], 0.0f64);
    for p in &img.px {
        for c in 0..3 {
            sum[c] += p[c] as f64;
        }
        n += p[3] as f64;
    }
    if n <= 0.0 {
        return [0.0; 3];
    }
    sum.map(|v| (v / n) as f32)
}

/// Bounding box of where alpha > 0: x0, y0, x1, y1.
fn bounds(alpha: &[f32], w: usize, h: usize) -> (f32, f32, f32, f32) {
    let (mut x0, mut y0, mut x1, mut y1) = (w, h, 0, 0);
    for y in 0..h {
        for x in 0..w {
            if alpha[y * w + x] > 0.0 {
                x0 = x0.min(x);
                y0 = y0.min(y);
                x1 = x1.max(x + 1);
                y1 = y1.max(y + 1);
            }
        }
    }
    (x0 as f32, y0 as f32, x1 as f32, y1 as f32)
}

/// Φ(x), the standard normal CDF: the edge of a Gaussian-blurred shape.
pub fn normal_cdf(x: f32) -> f32 {
    0.5 * (1.0 + erf(x / std::f32::consts::SQRT_2))
}

fn erf(x: f32) -> f32 {
    // Abramowitz & Stegun 7.1.26
    let s = x.signum();
    let x = x.abs();
    let t = 1.0 / (1.0 + 0.327_591_1 * x);
    let y = 1.0 - (((((1.061_405_4 * t - 1.453_152_1) * t) + 1.421_413_7) * t - 0.284_496_74) * t + 0.254_829_6) * t * (-x * x).exp();
    s * y
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn cdf_shape() {
        assert!((normal_cdf(0.0) - 0.5).abs() < 1e-5);
        assert!(normal_cdf(3.0) > 0.99);
        assert!(normal_cdf(-3.0) < 0.01);
    }

    #[test]
    fn highlight_faces_the_light() {
        let up = [0.0, -1.0];
        let lit = highlight(1.0, up, [0.0, -1.0], 10.0, 3.0);
        let away = highlight(1.0, [0.0, 1.0], [0.0, -1.0], 10.0, 3.0);
        let deep = highlight(30.0, up, [0.0, -1.0], 10.0, 3.0);
        assert!(lit > 0.5, "{lit}");
        assert_eq!(away, 0.0);
        assert_eq!(deep, 0.0);
    }
}
