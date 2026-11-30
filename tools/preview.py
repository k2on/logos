#!/usr/bin/env python3
"""preview.py INPUT [INPUT ...] -o SHEET.png [--bg "#RRGGBB"] [--fill 0.8]

Puts icons in an app-icon template, the way they'll be seen: each one big,
and at the small sizes it has to survive (128 down to 16 px), in light and
dark, on home-screen-like backgrounds. Renders with glassicon.

An INPUT is either an .icon bundle, or a bare render (PNG with a
transparent background, e.g. from icons/3d): that is fitted onto the icon
canvas over an automatic gradient of --bg, as icons/make.py does, or with
--bleed used edge to edge as rendered (a scene framed as the whole icon,
e.g. FRAMING=bleed)."""

import argparse
import math
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
GLASSICON = ROOT / "glassicon/target/release/glassicon"
SMALL = [128, 64, 32, 16]


def fit(render, fill=0.8, lift=0.02, shift=(0.0, 0.0)):
    """The render's subject, scaled so its larger side is `fill` of a
    1024 canvas and centred (raised by `lift`, for optical balance), then
    moved by `shift` (fractions of the canvas). A fill over 1, or a shift,
    makes an oversized design that the icon's edge crops."""
    im = Image.open(render).convert("RGBA")
    # The object is what's nearly opaque. Its floor shadow is kept only
    # where it touches down: a soft ellipse round the bottom of the object,
    # fading out (the shadow catcher otherwise leaves a faint box).
    solid = im.getchannel("A").point(lambda v: 255 if v > 200 else 0)
    x0, y0, x1, y1 = solid.getbbox()
    cx, cy = (x0 + x1) / 2, y1 - (y1 - y0) * 0.08
    rx, ry = (x1 - x0) / 2 * 1.05, (y1 - y0) * 0.22
    alpha = im.getchannel("A")
    px = alpha.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            a = px[x, y]
            if 0 < a <= 200:
                d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
                px[x, y] = int(a * math.exp(-1.6 * d))
    im.putalpha(alpha)
    box = im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    subject = im.crop(box)
    k = fill * 1024 / max(subject.size)
    subject = subject.resize((round(subject.width * k), round(subject.height * k)), Image.LANCZOS)
    canvas = Image.new("RGBA", (1024, 1024))
    x = (1024 - subject.width) // 2 + round(shift[0] * 1024)
    y = (1024 - subject.height) // 2 - round(lift * 1024) + round(shift[1] * 1024)
    # Paste through a bigger canvas: an oversized subject may start off-canvas.
    big = Image.new("RGBA", (3072, 3072))
    big.alpha_composite(subject, (1024 + x, 1024 + y))
    canvas.alpha_composite(big.crop((1024, 1024, 2048, 2048)))
    return canvas


def bleed(render):
    """A render framed as the whole icon (edge to edge, cropped by the icon's
    shape): used as it is, only resized to the canvas."""
    return Image.open(render).convert("RGBA").resize((1024, 1024), Image.LANCZOS)


def bundle_for(render, bg, fill, shift, tmp, tag=""):
    root = tmp / (pathlib.Path(render).stem + tag + ".icon")
    (root / "Assets").mkdir(parents=True)
    (bleed(render) if fill is None else fit(render, fill, shift=shift)).save(root / "Assets/art.png")
    h = bg.lstrip("#")
    colour = "srgb:" + ",".join(f"{int(h[i:i + 2], 16) / 255:.5f}" for i in (0, 2, 4)) + ",1.00000"
    (root / "icon.json").write_text(json.dumps({
        "fill": {"automatic-gradient": colour},
        "fill-specializations": [{"value": {"automatic-gradient": colour}},
                                 {"appearance": "dark", "value": "system-dark"}],
        "groups": [{"layers": [{"image-name": "art.png", "name": "art", "glass": False}],
                    "shadow": {"kind": "neutral", "opacity": 0.5}}],
    }, indent=2))
    return root


def render(bundle, appearance, out):
    subprocess.run([GLASSICON, bundle, "-o", out, "--size", "1024", "--appearance", appearance], check=True)
    return Image.open(out).convert("RGBA")


def font(size):
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/System/Library/Fonts/SFNS.ttf"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return ImageFont.load_default()


def panel(icon, name, appearance):
    """One icon on one background: big, then the small sizes, labelled."""
    bg, fg = ((242, 242, 247), (60, 60, 67)) if appearance == "light" else ((28, 28, 30), (235, 235, 245))
    big = 360
    w = 40 + big + 40 + sum(s + 28 for s in SMALL) + 20
    h = 40 + big + 70
    im = Image.new("RGB", (w, h), bg)
    d = ImageDraw.Draw(im)
    im.paste(icon.resize((big, big), Image.LANCZOS), (40, 40), icon.resize((big, big), Image.LANCZOS))
    d.text((40, 40 + big + 18), f"{name} · {appearance}", fill=fg, font=font(22))
    x = 40 + big + 40
    for s in SMALL:
        small = icon.resize((s, s), Image.LANCZOS)
        y = 40 + (big - s) // 2
        im.paste(small, (x, y), small)
        d.text((x, 40 + big + 18), f"{s}px", fill=fg, font=font(18))
        x += s + 28
    return im


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--bg", default="#0A84FF", help="background colour for bare renders")
    ap.add_argument("--fill", type=float, nargs="+", default=[0.8],
                    help="how much of the canvas a bare render fills (over 1: oversized, cropped); several to compare")
    ap.add_argument("--shift", type=float, nargs=2, default=(0.0, 0.0), metavar=("X", "Y"),
                    help="move a bare render by this fraction of the canvas")
    ap.add_argument("--bleed", action="store_true",
                    help="a bare render already framed as the whole icon: use it edge to edge, uncropped and unscaled")
    a = ap.parse_args()
    if not GLASSICON.exists():
        sys.exit(f"build glassicon first: cd {ROOT / 'glassicon'} && cargo build --release")
    tmp = pathlib.Path(tempfile.mkdtemp())
    rows = []
    for item in a.inputs:
        p = pathlib.Path(item)
        if p.suffix == ".icon":
            variants = [(p, "")]
        elif a.bleed:
            variants = [(bundle_for(p, a.bg, None, a.shift, tmp, "@bleed"), " bleed")]
        else:
            variants = [(bundle_for(p, a.bg, f, a.shift, tmp, f"@{f:g}"), f" fill {f:g}") for f in a.fill]
        for bundle, label in variants:
            for appearance in ("light", "dark"):
                icon = render(bundle, appearance, tmp / f"{pathlib.Path(bundle).stem}-{appearance}.png")
                rows.append(panel(icon, p.stem + label, appearance))
    sheet = Image.new("RGB", (max(r.width for r in rows), sum(r.height for r in rows)), (0, 0, 0))
    y = 0
    for r in rows:
        sheet.paste(r, (0, y))
        y += r.height
    sheet.save(a.out)
    shutil.rmtree(tmp)
    print(a.out)


if __name__ == "__main__":
    main()
