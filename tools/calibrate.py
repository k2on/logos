#!/usr/bin/env python3
"""calibrate.py REFERENCE_DIR [ICON ...]

START below mirrors params.rs; keep them in step.

Tunes glassicon's params.rs amounts against Apple's renders (REFERENCE_DIR
holds <icon>-light.png and <icon>-dark.png from the reference workflow) by
coordinate descent on the mean pixel difference, and prints the best
values. Needs a release build of glassicon (glassicon/target/release)."""

import concurrent.futures as cf
import os
import pathlib
import subprocess
import sys
import tempfile

from PIL import Image, ImageChops, ImageStat

from compare import to_srgb

ROOT = pathlib.Path(__file__).resolve().parent.parent
BIN = ROOT / "glassicon/target/release/glassicon"
# The bundles the references were rendered from (default: icons/ here).
ICONS = pathlib.Path(os.environ.get("ICONS", ROOT / "icons"))
SIZE = 256

START = {
    "bevel": 3, "refraction": 39, "content_refraction": 2.65, "frost": 3, "edge_frost": 6,
    "frost_tint": 0.0, "translucency": 0.8, "translucency_top": 0.0, "shadow_strength": 0.15,
    "shadow_offset": 15.0, "shadow_blur": 18.0, "key_width": 70.0, "key_strength": 0.15,
    "fill_strength": 0.0, "rim_width": 1.6, "rim_offset": 11.3, "rim_strength": 0.34,
    "body_light": 0.075, "icon_rim_width": 22, "icon_rim_strength": 0.0,
    "icon_rim_front": 0.62, "icon_rim_back": 0.41, "light_x": -0.707, "light_y": -0.707,
}


def flat(img):
    white = Image.new("RGBA", img.size, (255, 255, 255, 255))
    return Image.alpha_composite(white, img.convert("RGBA")).convert("RGB")


def main():
    ref_dir = pathlib.Path(sys.argv[1])
    icons = sys.argv[2:] or sorted({p.stem.rsplit("-", 1)[0] for p in ref_dir.glob("*.png")})
    cases = [(i, mode) for i in icons for mode in ("light", "dark")]
    refs = {c: flat(to_srgb(Image.open(ref_dir / f"{c[0]}-{c[1]}.png")).resize((SIZE, SIZE), Image.LANCZOS)) for c in cases}
    tmp = pathlib.Path(tempfile.mkdtemp())

    def score(params):
        sets = [a for k, v in params.items() for a in ("--set", f"{k}={v}")]

        def one(c):
            out = tmp / f"{c[0]}-{c[1]}.png"
            subprocess.run([BIN, ICONS / f"{c[0]}.icon", "-o", out, "--size", str(SIZE),
                            "--appearance", c[1], *sets], check=True)
            diff = ImageChops.difference(flat(Image.open(out)), refs[c])
            return sum(ImageStat.Stat(diff).mean) / 3

        with cf.ThreadPoolExecutor() as ex:
            return sum(ex.map(one, cases)) / len(cases)

    best = dict(START)
    best_score = score(best)
    print(f"start {best_score:.3f}", flush=True)
    for step in (0.5, 0.25, 0.12):
        improved = True
        while improved:
            improved = False
            for k in list(best):
                for direction in (1, -1):
                    trial = dict(best)
                    v = best[k]
                    trial[k] = round(v * (1 + direction * step) if abs(v) > 1e-3 else direction * step, 4)
                    s = score(trial)
                    if s < best_score - 1e-3:
                        best, best_score, improved = trial, s, True
                        print(f"{k} = {trial[k]}  → {s:.3f}", flush=True)
                        break
    print("\nbest", best_score)
    for k, v in best.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
