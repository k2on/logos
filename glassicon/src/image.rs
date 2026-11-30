//! A float RGBA image (premultiplied, sRGB-encoded values in 0..1), with the
//! sampling and blurring the passes need.

pub type Px = [f32; 4];

#[derive(Clone)]
pub struct Image {
    pub w: usize,
    pub h: usize,
    pub px: Vec<Px>,
}

impl Image {
    pub fn new(w: usize, h: usize) -> Self {
        Image { w, h, px: vec![[0.0; 4]; w * h] }
    }

    #[inline]
    pub fn get(&self, x: usize, y: usize) -> Px {
        self.px[y * self.w + x]
    }

    #[inline]
    pub fn at(&mut self, x: usize, y: usize) -> &mut Px {
        &mut self.px[y * self.w + x]
    }

    /// Bilinear sample at a point in pixel space (pixel centres at i + 0.5),
    /// clamped to the edges.
    pub fn sample(&self, x: f32, y: f32) -> Px {
        let fx = (x - 0.5).clamp(0.0, (self.w - 1) as f32);
        let fy = (y - 0.5).clamp(0.0, (self.h - 1) as f32);
        let x0 = fx.floor() as usize;
        let y0 = fy.floor() as usize;
        let x1 = (x0 + 1).min(self.w - 1);
        let y1 = (y0 + 1).min(self.h - 1);
        let tx = fx - x0 as f32;
        let ty = fy - y0 as f32;
        let a = self.get(x0, y0);
        let b = self.get(x1, y0);
        let c = self.get(x0, y1);
        let d = self.get(x1, y1);
        let mut out = [0.0; 4];
        for i in 0..4 {
            let top = a[i] + (b[i] - a[i]) * tx;
            let bot = c[i] + (d[i] - c[i]) * tx;
            out[i] = top + (bot - top) * ty;
        }
        out
    }

    /// Source-over: `self` drawn under `top`.
    pub fn draw(&mut self, top: &Image) {
        for (d, s) in self.px.iter_mut().zip(&top.px) {
            *d = over(*s, *d);
        }
    }

    /// Gaussian blur (three box passes each way), premultiplied, edge-clamped.
    pub fn blurred(&self, sigma: f32) -> Image {
        if sigma < 0.3 {
            return self.clone();
        }
        let mut cur = self.clone();
        let mut tmp = Image::new(self.w, self.h);
        for r in box_radii(sigma) {
            box_pass(&cur, &mut tmp, r, true);
            box_pass(&tmp, &mut cur, r, false);
        }
        cur
    }
}

#[inline]
pub fn over(s: Px, d: Px) -> Px {
    let k = 1.0 - s[3];
    [s[0] + d[0] * k, s[1] + d[1] * k, s[2] + d[2] * k, s[3] + d[3] * k]
}

#[inline]
pub fn scale(p: Px, k: f32) -> Px {
    [p[0] * k, p[1] * k, p[2] * k, p[3] * k]
}

#[inline]
pub fn lerp(a: Px, b: Px, t: f32) -> Px {
    [
        a[0] + (b[0] - a[0]) * t,
        a[1] + (b[1] - a[1]) * t,
        a[2] + (b[2] - a[2]) * t,
        a[3] + (b[3] - a[3]) * t,
    ]
}

/// Straight (unpremultiplied) colour of a pixel.
#[inline]
pub fn unpremul(p: Px) -> [f32; 3] {
    if p[3] <= 1e-4 {
        return [0.0; 3];
    }
    [p[0] / p[3], p[1] / p[3], p[2] / p[3]]
}

#[inline]
pub fn sat(x: f32) -> f32 {
    x.clamp(0.0, 1.0)
}

#[inline]
pub fn luma(c: [f32; 3]) -> f32 {
    0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
}

/// Radii of three box blurs that together approximate a Gaussian of `sigma`.
fn box_radii(sigma: f32) -> [usize; 3] {
    let n = 3.0;
    let ideal = (12.0 * sigma * sigma / n + 1.0).sqrt();
    let mut wl = ideal.floor() as i32;
    if wl % 2 == 0 {
        wl -= 1;
    }
    let wu = wl + 2;
    let wlf = wl as f32;
    let m = ((12.0 * sigma * sigma - n * wlf * wlf - 4.0 * n * wlf - 3.0 * n) / (-4.0 * wlf - 4.0)).round() as i32;
    let mut out = [0usize; 3];
    for (i, o) in out.iter_mut().enumerate() {
        let w = if (i as i32) < m { wl } else { wu };
        *o = ((w.max(1) - 1) / 2) as usize;
    }
    out
}

fn box_pass(src: &Image, dst: &mut Image, r: usize, horizontal: bool) {
    let (len, lines) = if horizontal { (src.w, src.h) } else { (src.h, src.w) };
    let idx = |line: usize, i: usize| if horizontal { line * src.w + i } else { i * src.w + line };
    let norm = 1.0 / (2 * r + 1) as f32;
    let ri = r as isize;
    for line in 0..lines {
        let mut acc = [0.0f32; 4];
        let fetch = |i: isize| -> Px { src.px[idx(line, i.clamp(0, len as isize - 1) as usize)] };
        for i in -ri..=ri {
            let p = fetch(i);
            for c in 0..4 {
                acc[c] += p[c];
            }
        }
        for i in 0..len {
            dst.px[idx(line, i)] = scale(acc, norm);
            let add = fetch(i as isize + ri + 1);
            let sub = fetch(i as isize - ri);
            for c in 0..4 {
                acc[c] += add[c] - sub[c];
            }
        }
    }
}

/// A stack of progressively blurrier copies, sampled by blur radius with
/// interpolation between levels (the way a mip pyramid is sampled by LOD).
pub struct BlurStack {
    sigmas: Vec<f32>,
    levels: Vec<Image>,
}

impl BlurStack {
    /// Levels at sigma 0, unit, 2·unit, 4·unit, … up to `max_sigma`.
    pub fn new(img: &Image, unit: f32, max_sigma: f32) -> Self {
        let mut sigmas = vec![0.0];
        let mut levels = vec![img.clone()];
        let mut s = unit.max(0.5);
        loop {
            sigmas.push(s);
            levels.push(img.blurred(s));
            if s >= max_sigma {
                break;
            }
            s *= 2.0;
        }
        BlurStack { sigmas, levels }
    }

    pub fn sample(&self, x: f32, y: f32, sigma: f32) -> Px {
        let last = self.sigmas.len() - 1;
        if sigma <= 0.0 {
            return self.levels[0].sample(x, y);
        }
        if sigma >= self.sigmas[last] {
            return self.levels[last].sample(x, y);
        }
        let mut i = 0;
        while self.sigmas[i + 1] < sigma {
            i += 1;
        }
        let (s0, s1) = (self.sigmas[i], self.sigmas[i + 1]);
        let t = (sigma - s0) / (s1 - s0);
        lerp(self.levels[i].sample(x, y), self.levels[i + 1].sample(x, y), t)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn blur_preserves_flat_colour() {
        let mut img = Image::new(16, 16);
        img.px.iter_mut().for_each(|p| *p = [0.2, 0.4, 0.6, 1.0]);
        let b = img.blurred(3.0);
        for p in &b.px {
            assert!((p[1] - 0.4).abs() < 1e-4);
        }
    }

    #[test]
    fn blur_spreads_a_point() {
        let mut img = Image::new(31, 31);
        *img.at(15, 15) = [1.0; 4];
        let b = img.blurred(2.0);
        let total: f32 = b.px.iter().map(|p| p[3]).sum();
        assert!((total - 1.0).abs() < 1e-3);
        assert!(b.get(15, 15)[3] > b.get(18, 15)[3]);
        assert!(b.get(18, 15)[3] > 0.0);
    }
}
