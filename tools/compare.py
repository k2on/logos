#!/usr/bin/env python3
"""compare.py REFERENCE_DIR OURS_DIR OUT_DIR

For each PNG in both directories: a side-by-side image (reference, ours,
difference ×4) in OUT_DIR, and a Markdown table of mean absolute
difference (0–255, RGBA over white) on stdout, worst first."""

import pathlib
import sys

from PIL import Image, ImageChops


def flat(path, size):
    img = Image.open(path).convert("RGBA").resize((size, size), Image.LANCZOS)
    white = Image.new("RGBA", img.size, (255, 255, 255, 255))
    return Image.alpha_composite(white, img).convert("RGB")


def main():
    ref_dir, ours_dir, out_dir = map(pathlib.Path, sys.argv[1:4])
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for ref in sorted(ref_dir.glob("*.png")):
        ours = ours_dir / ref.name
        if not ours.exists():
            rows.append((ref.stem, None))
            continue
        size = 512
        a, b = flat(ref, size), flat(ours, size)
        diff = ImageChops.difference(a, b)
        score = sum(sum(px) for px in diff.getdata()) / (size * size * 3)
        boosted = diff.point(lambda v: min(255, v * 4))
        sheet = Image.new("RGB", (size * 3, size), "white")
        for i, im in enumerate((a, b, boosted)):
            sheet.paste(im, (i * size, 0))
        sheet.save(out_dir / f"{ref.stem}.png")
        rows.append((ref.stem, score))

    print("| icon | mean difference (0–255) |\n|---|---|")
    for name, score in sorted(rows, key=lambda r: -(r[1] or 1e9)):
        print(f"| {name} | {'missing' if score is None else f'{score:.1f}'} |")
    scored = [s for _, s in rows if s is not None]
    if scored:
        print(f"\n**Average: {sum(scored) / len(scored):.1f}** over {len(scored)} renders")


if __name__ == "__main__":
    main()
