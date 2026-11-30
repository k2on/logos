//! Layer blend modes, on premultiplied pixels (the W3C compositing formulas).

use crate::image::Px;
use crate::model::Blend;

pub fn blend(dst: Px, src: Px, mode: Blend) -> Px {
    let (sa, da) = (src[3], dst[3]);
    match mode {
        Blend::Normal => return crate::image::over(src, dst),
        Blend::PlusLighter => {
            return [(src[0] + dst[0]).min(1.0), (src[1] + dst[1]).min(1.0), (src[2] + dst[2]).min(1.0), (sa + da).min(1.0)];
        }
        Blend::PlusDarker => {
            let a = (sa + da).min(1.0);
            let c = |s: f32, d: f32| (a - ((sa - s) + (da - d))).max(0.0);
            return [c(src[0], dst[0]), c(src[1], dst[1]), c(src[2], dst[2]), a];
        }
        _ => {}
    }
    let mut out = [0.0; 4];
    for i in 0..3 {
        let cs = if sa > 0.0 { src[i] / sa } else { 0.0 };
        let cb = if da > 0.0 { dst[i] / da } else { 0.0 };
        let b = separable(cb, cs, mode);
        out[i] = (1.0 - da) * src[i] + (1.0 - sa) * dst[i] + sa * da * b;
    }
    out[3] = sa + da * (1.0 - sa);
    out
}

fn separable(cb: f32, cs: f32, mode: Blend) -> f32 {
    let hard = |cb: f32, cs: f32| if cs <= 0.5 { cb * 2.0 * cs } else { screen(cb, 2.0 * cs - 1.0) };
    match mode {
        Blend::Multiply => cb * cs,
        Blend::Screen => screen(cb, cs),
        Blend::Overlay => hard(cs, cb),
        Blend::Darken => cb.min(cs),
        Blend::Lighten => cb.max(cs),
        Blend::ColorDodge => {
            if cb <= 0.0 {
                0.0
            } else if cs >= 1.0 {
                1.0
            } else {
                (cb / (1.0 - cs)).min(1.0)
            }
        }
        Blend::ColorBurn => {
            if cb >= 1.0 {
                1.0
            } else if cs <= 0.0 {
                0.0
            } else {
                1.0 - ((1.0 - cb) / cs).min(1.0)
            }
        }
        Blend::HardLight => hard(cb, cs),
        Blend::SoftLight => {
            if cs <= 0.5 {
                cb - (1.0 - 2.0 * cs) * cb * (1.0 - cb)
            } else {
                let d = if cb <= 0.25 { ((16.0 * cb - 12.0) * cb + 4.0) * cb } else { cb.sqrt() };
                cb + (2.0 * cs - 1.0) * (d - cb)
            }
        }
        _ => cs,
    }
}

fn screen(a: f32, b: f32) -> f32 {
    a + b - a * b
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn multiply_and_screen() {
        let d = [0.5, 0.5, 0.5, 1.0];
        let s = [0.5, 1.0, 0.0, 1.0];
        let m = blend(d, s, Blend::Multiply);
        assert!((m[0] - 0.25).abs() < 1e-6 && (m[1] - 0.5).abs() < 1e-6 && m[2].abs() < 1e-6);
        let sc = blend(d, s, Blend::Screen);
        assert!((sc[0] - 0.75).abs() < 1e-6 && (sc[1] - 1.0).abs() < 1e-6);
    }

    #[test]
    fn blends_only_where_both_exist() {
        // Over a transparent backdrop every mode is plain source.
        let s = [0.2, 0.4, 0.6, 1.0];
        for mode in [Blend::Multiply, Blend::Overlay, Blend::ColorBurn, Blend::SoftLight] {
            let r = blend([0.0; 4], s, mode);
            assert!((r[0] - 0.2).abs() < 1e-6 && (r[3] - 1.0).abs() < 1e-6);
        }
    }
}
