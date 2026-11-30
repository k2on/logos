#!/usr/bin/env python3
"""grid.py APPLE_DIR OURS_DIR OUT.png [SEED]

The mixed-grid test: Apple's own app icons (from the reference workflow's
apple-benchmark artifact) shuffled together with ours, unlabeled, so you
can see which of ours give themselves away. Prints the order (A = Apple,
O = ours). Light renders only: macOS gives no dark versions of its icons."""

import pathlib
import random
import sys

from PIL import Image

from compare import to_srgb


def body(path):
    """An icon cut to its shape (macOS pads its icons and adds a shadow)."""
    im = to_srgb(Image.open(path))
    bbox = im.getchannel("A").point(lambda v: 255 if v > 230 else 0).getbbox()
    im = im.crop(bbox)
    im.putalpha(im.getchannel("A").point(lambda v: v if v > 230 else 0))
    return im


def main():
    apple_dir, ours_dir, out = map(pathlib.Path, sys.argv[1:4])
    seed = int(sys.argv[4]) if len(sys.argv) > 4 else 7
    apple = sorted(apple_dir.glob("*-light.png"))
    ours = sorted(ours_dir.glob("*-light.png"))
    rng = random.Random(seed)
    rng.shuffle(apple)
    items = [(p, "A", body) for p in apple[:18]] + [(p, "O", lambda p: to_srgb(Image.open(p))) for p in ours]
    rng.shuffle(items)
    cols, cell, pad = 7, 150, 24
    rows = (len(items) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (cell + pad) + pad, rows * (cell + pad) + pad), (242, 242, 247))
    for i, (p, _, load) in enumerate(items):
        im = load(p).resize((cell, cell), Image.LANCZOS)
        sheet.paste(im, (pad + (i % cols) * (cell + pad), pad + (i // cols) * (cell + pad)), im)
    sheet.save(out)
    print("".join(k for _, k, _ in items))


if __name__ == "__main__":
    main()
