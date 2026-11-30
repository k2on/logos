//! The shape map: for each pixel, the signed distance to a shape's edge and
//! the edge's outward normal.

use crate::image::sat;

const FAR: f32 = 1e20;

pub struct ShapeMap {
    pub w: usize,
    pub h: usize,
    /// Signed distance to the edge in pixels: positive inside, negative outside.
    pub dist: Vec<f32>,
    /// Unit outward normal (zero where there is no gradient).
    pub normal: Vec<[f32; 2]>,
}

impl ShapeMap {
    /// Builds the map from coverage (alpha, 0..1). `smooth` is how many
    /// pixels to soften the distance over before taking normals (so a
    /// pixelated edge still lights smoothly); `ovalize` (0..1) bends the
    /// normals toward the shape's centre, for a pillowy, domed look.
    pub fn new(w: usize, h: usize, alpha: &[f32], smooth: f32, ovalize: f32) -> ShapeMap {
        let inside: Vec<bool> = alpha.iter().map(|&a| a >= 0.5).collect();
        let to_out = edt(w, h, &inside, false);
        let to_in = edt(w, h, &inside, true);
        let mut dist = vec![0.0; w * h];
        for i in 0..w * h {
            let a = alpha[i];
            dist[i] = if inside[i] { to_out[i].sqrt() - 0.5 } else { -(to_in[i].sqrt() - 0.5) };
            // Sub-pixel edge position from partial coverage.
            if a > 0.0 && a < 1.0 && dist[i].abs() <= 1.0 {
                dist[i] = a - 0.5;
            }
        }

        let soft = blur1(w, h, &dist, smooth);
        let (mut cx, mut cy, mut n) = (0.0f64, 0.0f64, 0.0f64);
        for (i, &a) in alpha.iter().enumerate() {
            cx += (i % w) as f64 * a as f64;
            cy += (i / w) as f64 * a as f64;
            n += a as f64;
        }
        let centre = if n > 0.0 { ((cx / n) as f32, (cy / n) as f32) } else { (w as f32 / 2.0, h as f32 / 2.0) };

        let mut normal = vec![[0.0; 2]; w * h];
        for y in 0..h {
            for x in 0..w {
                let at = |x: isize, y: isize| soft[(y.clamp(0, h as isize - 1) as usize) * w + x.clamp(0, w as isize - 1) as usize];
                let (xi, yi) = (x as isize, y as isize);
                // The distance grows inward, so the outward normal is minus its gradient.
                let gx = -(at(xi + 1, yi) - at(xi - 1, yi));
                let gy = -(at(xi, yi + 1) - at(xi, yi - 1));
                let len = (gx * gx + gy * gy).sqrt();
                if len < 1e-6 {
                    continue;
                }
                let (mut nx, mut ny) = (gx / len, gy / len);
                if ovalize > 0.0 {
                    let (rx, ry) = (x as f32 - centre.0, y as f32 - centre.1);
                    let rl = (rx * rx + ry * ry).sqrt();
                    if rl > 1e-3 {
                        nx += (rx / rl - nx) * ovalize;
                        ny += (ry / rl - ny) * ovalize;
                        let l = (nx * nx + ny * ny).sqrt().max(1e-6);
                        nx /= l;
                        ny /= l;
                    }
                }
                normal[y * w + x] = [nx, ny];
            }
        }
        ShapeMap { w, h, dist, normal }
    }

    /// Distance at a pixel, clamped to the map.
    pub fn d(&self, x: isize, y: isize) -> f32 {
        let x = x.clamp(0, self.w as isize - 1) as usize;
        let y = y.clamp(0, self.h as isize - 1) as usize;
        self.dist[y * self.w + x]
    }

    /// Antialiased coverage at a pixel (0.5 on the edge).
    pub fn coverage(&self, i: usize) -> f32 {
        sat(self.dist[i] + 0.5)
    }
}

/// Squared Euclidean distance from every pixel to the nearest pixel whose
/// `inside` equals `seed` (Felzenszwalb & Huttenlocher, separable).
fn edt(w: usize, h: usize, inside: &[bool], seed: bool) -> Vec<f32> {
    let mut g: Vec<f32> = inside.iter().map(|&v| if v == seed { 0.0 } else { FAR }).collect();
    let n = w.max(h);
    let (mut f, mut d, mut v, mut z) = (vec![0.0; n], vec![0.0; n], vec![0usize; n], vec![0.0; n + 1]);
    for x in 0..w {
        for y in 0..h {
            f[y] = g[y * w + x];
        }
        edt_1d(&f[..h], &mut d[..h], &mut v, &mut z);
        for y in 0..h {
            g[y * w + x] = d[y];
        }
    }
    for y in 0..h {
        f[..w].copy_from_slice(&g[y * w..y * w + w]);
        edt_1d(&f[..w], &mut d[..w], &mut v, &mut z);
        g[y * w..y * w + w].copy_from_slice(&d[..w]);
    }
    g
}

fn edt_1d(f: &[f32], d: &mut [f32], v: &mut [usize], z: &mut [f32]) {
    let n = f.len();
    let mut k = 0usize;
    v[0] = 0;
    z[0] = -FAR;
    z[1] = FAR;
    for q in 1..n {
        let qf = q as f32;
        loop {
            let vk = v[k] as f32;
            let s = ((f[q] + qf * qf) - (f[v[k]] + vk * vk)) / (2.0 * qf - 2.0 * vk);
            if s <= z[k] && k > 0 {
                k -= 1;
                continue;
            }
            if s <= z[k] {
                // k == 0: q replaces the only parabola.
                v[0] = q;
                z[0] = -FAR;
                z[1] = FAR;
                break;
            }
            k += 1;
            v[k] = q;
            z[k] = s;
            z[k + 1] = FAR;
            break;
        }
    }
    k = 0;
    for (q, out) in d.iter_mut().enumerate() {
        while z[k + 1] < q as f32 {
            k += 1;
        }
        let dq = q as f32 - v[k] as f32;
        *out = dq * dq + f[v[k]];
    }
}

/// A separable Gaussian-ish blur (three box passes) of one channel.
fn blur1(w: usize, h: usize, src: &[f32], sigma: f32) -> Vec<f32> {
    if sigma < 0.3 {
        return src.to_vec();
    }
    let mut img = crate::image::Image::new(w, h);
    for (p, &v) in img.px.iter_mut().zip(src) {
        *p = [v, 0.0, 0.0, 0.0];
    }
    img.blurred(sigma).px.iter().map(|p| p[0]).collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    fn disc(size: usize, r: f32) -> Vec<f32> {
        let c = size as f32 / 2.0;
        (0..size * size)
            .map(|i| {
                let (x, y) = ((i % size) as f32 + 0.5 - c, (i / size) as f32 + 0.5 - c);
                sat(r - (x * x + y * y).sqrt() + 0.5)
            })
            .collect()
    }

    #[test]
    fn distance_of_a_disc() {
        let n = 64;
        let m = ShapeMap::new(n, n, &disc(n, 20.0), 0.0, 0.0);
        // Centre is about 20px from the edge; a point 30px out is about -10.
        assert!((m.d(32, 32) - 20.0).abs() < 1.5, "{}", m.d(32, 32));
        assert!((m.d(62, 32) + 10.0).abs() < 1.5, "{}", m.d(62, 32));
        assert!(m.d(52, 32).abs() < 1.0);
    }

    #[test]
    fn normals_point_outward() {
        let n = 64;
        let m = ShapeMap::new(n, n, &disc(n, 20.0), 1.0, 0.0);
        let right = m.normal[32 * n + 50];
        let top = m.normal[14 * n + 32];
        assert!(right[0] > 0.9, "{right:?}");
        assert!(top[1] < -0.9, "{top:?}");
    }
}
