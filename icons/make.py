#!/usr/bin/env python3
"""Writes an Icon Composer .icon bundle for each k2on/os service into this
directory, each drawn from scratch for what the service does (not the logo
of the software behind it): icon.json plus one SVG per layer, on the 1024pt
canvas so every layer sits at the centre with no position. Run it again
after changing a design; render with `glassicon <name>.icon`.

Icon Composer draws an SVG's fills only (strokes are ignored), so every
line here is a filled outline: `line()` turns a centreline into one.

Each icon has a coloured background and up to two glass groups: `back`,
tinted shapes behind, and `front`, the white glyph. `detail` layers sit
on the front glass, flat (glass: false), in the background colour. In
dark mode Icon Composer gives the white glass the background colour, so
the details turn white there."""

import json
import math
import pathlib
import shutil

HERE = pathlib.Path(__file__).resolve().parent


def svg(body):
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" '
        f'viewBox="0 0 1024 1024" fill="#fff">{body}</svg>\n'
    )


# --- geometry: centrelines, and filled outlines of them -----------------


def arc(cx, cy, r, a0, a1, n=72):
    """Points on a circle, angles in degrees (0 = right, 90 = down)."""
    return [
        (cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
         cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
        for i in range(n + 1)
    ]


def cubic(p0, p1, p2, p3, n=48):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        pts.append(tuple(u**3 * a + 3 * u * u * t * b + 3 * u * t * t * c + t**3 * d
                         for a, b, c, d in zip(p0, p1, p2, p3)))
    return pts


def line(pts, w):
    """A filled outline of the polyline `pts`, `w` wide, with round ends."""
    h = w / 2
    left, right = [], []
    for i, (x, y) in enumerate(pts):
        ax, ay = pts[max(i - 1, 0)]
        bx, by = pts[min(i + 1, len(pts) - 1)]
        tx, ty = bx - ax, by - ay
        tl = math.hypot(tx, ty) or 1
        nx, ny = -ty / tl * h, tx / tl * h
        left.append((x + nx, y + ny))
        right.append((x - nx, y - ny))
    ring = left + right[::-1]
    d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in ring) + "Z"
    ends = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{h:.1f}"/>' for x, y in (pts[0], pts[-1]))
    return f'<path d="{d}"/>{ends}'


def seg(x1, y1, x2, y2, w):
    return line([(x1, y1), (x2, y2)], w)


def rrect(x, y, w, h, r):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}"/>'


def circle(cx, cy, r):
    return f'<circle cx="{cx}" cy="{cy}" r="{r}"/>'


def p3(hex_colour, a=1.0):
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))
    return f"srgb:{r:.5f},{g:.5f},{b:.5f},{a:.5f}"


def star(cx, cy, r, pinch=0.16):
    """A four-pointed sparkle with curved sides."""
    k = r * pinch
    return (f'<path d="M{cx} {cy - r} C{cx + k} {cy - k} {cx + k} {cy - k} {cx + r} {cy} '
            f'C{cx + k} {cy + k} {cx + k} {cy + k} {cx} {cy + r} '
            f'C{cx - k} {cy + k} {cx - k} {cy + k} {cx - r} {cy} '
            f'C{cx - k} {cy - k} {cx - k} {cy - k} {cx} {cy - r} Z"/>')


# --- the icons ----------------------------------------------------------

# name: (background, back shapes or None, back colour, front glyph, detail or None)
ICONS = {
    "audio": (  # audiobooks: headphones
        "#FF8A00",
        line(arc(512, 560, 250, 180, 360), 84), "#FFD29A",
        rrect(228, 520, 150, 270, 66) + rrect(646, 520, 150, 270, 66),
        None,
    ),
    "cloud": (  # files: a cloud
        "#0A84FF",
        None, None,
        circle(392, 572, 150) + circle(578, 470, 200) + circle(736, 600, 124)
        + rrect(250, 560, 600, 164, 82),
        None,
    ),
    "dash": (  # monitoring: a gauge on a panel
        "#14A38B",
        rrect(212, 232, 600, 560, 110), "#86E3D2",
        line(arc(512, 640, 210, 180, 360), 76)
        + seg(512, 640, 636, 476, 60) + circle(512, 640, 62),
        None,
    ),
    "devices": (  # device management: a tablet behind a phone
        "#5E5CE6",
        rrect(196, 236, 440, 560, 70), "#BDBCFF",
        rrect(520, 360, 310, 500, 68),
        rrect(632, 396, 86, 22, 11),
    ),
    "git": (  # code: a branch
        "#2DA44E",
        seg(380, 300, 380, 724, 72) + line(cubic((644, 380), (644, 560), (380, 520), (380, 650)), 72), "#A6EBB8",
        circle(380, 290, 98) + circle(380, 734, 98) + circle(644, 370, 98),
        None,
    ),
    "harken": (  # announcements through the speakers: a speaker and its sound
        "#E09A1E",
        line(arc(560, 512, 140, -38, 38, 40), 62) + line(arc(560, 512, 250, -40, 40, 48), 62), "#FFE2A8",
        '<path d="M206 432 Q206 404 234 404 H348 L522 262 Q546 244 546 274 V750 Q546 780 522 762 L348 620 H234 Q206 620 206 592 Z"/>',
        None,
    ),
    "headscale": (  # VPN: a globe behind a padlock
        "#2E6F95",
        circle(456, 456, 262), "#A3D5F2",
        line(arc(456, 456, 262, 0, 360, 96), 30)
        + line(cubic((456, 194), (330, 300), (330, 612), (456, 718)), 30)
        + line(cubic((456, 194), (582, 300), (582, 612), (456, 718)), 30)
        + seg(214, 370, 698, 370, 30) + seg(214, 542, 698, 542, 30)
        + line(arc(712, 640, 74, 180, 360, 40), 50) + rrect(588, 630, 248, 206, 48),
        None,
    ),
    "home": (  # smart home: a house
        "#18A0FB",
        rrect(640, 250, 84, 180, 30), "#A8DCFF",
        '<path d="M512 212 Q530 212 546 226 L820 470 Q836 486 836 510 V760 Q836 812 784 812 H240 '
        'Q188 812 188 760 V510 Q188 486 204 470 L478 226 Q494 212 512 212 Z"/>',
        rrect(446, 586, 132, 226, 40),
    ),
    "keys": (  # people's age keys: a key
        "#F2B705",
        None, None,
        '<path fill-rule="evenodd" d="M384 220 A184 184 0 1 1 384 588 A184 184 0 1 1 384 220 Z '
        'M384 338 A66 66 0 1 0 384 470 A66 66 0 1 0 384 338 Z"/>'
        + seg(500, 520, 790, 810, 92) + seg(704, 724, 784, 644, 80) + seg(612, 632, 680, 564, 80),
        None,
    ),
    "mail": (  # mail: a letter rising out of its envelope
        "#3D7BF7",
        rrect(290, 206, 444, 420, 40), "#DCE8FF",
        '<path d="M196 430 L512 630 L828 430 V734 Q828 812 750 812 H274 Q196 812 196 734 Z"/>',
        None,
    ),
    "money": (  # budget: a coin
        "#805AD5",
        circle(512, 512, 320), "#F2CC5E",
        line(cubic((624, 404), (604, 330), (420, 326), (420, 428)) + cubic((420, 428), (420, 528), (624, 494), (624, 600))[1:]
             + cubic((624, 600), (624, 708), (412, 704), (398, 624))[1:], 76)
        + seg(512, 268, 512, 756, 62),
        None,
    ),
    "pass": (  # passwords: a shield with a keyhole
        "#175DDC",
        None, None,
        '<path fill-rule="evenodd" d="M512 190 L796 296 V512 C796 676 672 794 512 840 C352 794 228 676 228 512 V296 Z '
        'M512 404 A74 74 0 0 0 470 540 L448 664 H576 L554 540 A74 74 0 0 0 512 404 Z"/>',
        None,
    ),
    "photos": (  # photos: a picture
        "#F2545B",
        rrect(196, 244, 632, 536, 92), "#FFB3B6",
        '<path d="M240 736 L430 488 Q446 468 462 488 L568 626 L640 540 Q656 522 672 540 L790 736 Z"/>'
        + circle(660, 392, 70),
        None,
    ),
    "radicale": (  # calendar: a calendar page
        "#E5484D",
        None, None,
        rrect(214, 250, 596, 560, 80),
        '<path d="M214 330 Q214 250 294 250 H730 Q810 250 810 330 V410 H214 Z"/>'
        + "".join(circle(x, y, 34) for y in (510, 610, 710) for x in (340, 455, 570, 685) if not (y == 710 and x == 685)),
    ),
    "sivrad": (  # the assistant: a sparkle
        "#8E4EC6",
        star(752, 300, 104, 0.2), "#E3C8FF",
        star(486, 540, 300, 0.18),
        None,
    ),
    "waka": (  # time tracking: a clock
        "#0FA3B1",
        circle(512, 512, 320), "#9BE7EE",
        seg(512, 512, 512, 300, 70) + seg(512, 512, 650, 604, 70) + circle(512, 512, 56),
        None,
    ),
    "webdav": (  # contacts: a person's card
        "#F76B15",
        None, None,
        rrect(180, 276, 664, 472, 80),
        circle(366, 452, 74) + '<path d="M246 664 Q246 556 366 556 Q486 556 486 664 Z"/>'
        + seg(566, 440, 744, 440, 44) + seg(566, 526, 744, 526, 44) + seg(566, 612, 680, 612, 44),
    ),
}


def bundle(name, bg, back, back_colour, front, detail):
    root = HERE / f"{name}.icon"
    shutil.rmtree(root, ignore_errors=True)
    (root / "Assets").mkdir(parents=True)

    def layer(file, body, fill, glass=True, dark_fill=None):
        (root / "Assets" / file).write_text(svg(body))
        entry = {"image-name": file, "name": file.removesuffix(".svg"), "fill": {"solid": p3(fill)}}
        if dark_fill:
            entry["fill-specializations"] = [
                {"value": {"solid": p3(fill)}},
                {"appearance": "dark", "value": {"solid": p3(dark_fill)}},
            ]
            del entry["fill"]
        if not glass:
            entry["glass"] = False
        return entry

    front_layers = []
    if detail:
        # In dark the glyph takes the background colour, so the detail on it turns white.
        front_layers.append(layer("detail.svg", detail, bg, glass=False, dark_fill="#FFFFFF"))
    front_layers.append(layer("glyph.svg", front, "#FFFFFF"))
    groups = [{
        "name": "Front",
        "layers": front_layers,
        "shadow": {"kind": "neutral", "opacity": 0.5},
        "translucency": {"enabled": True, "value": 0.4},
    }]
    if back:
        groups.append({
            "name": "Back",
            "layers": [layer("back.svg", back, back_colour)],
            "shadow": {"kind": "layer-color", "opacity": 0.5},
            "translucency": {"enabled": True, "value": 0.5},
        })
    doc = {
        "fill": {"automatic-gradient": p3(bg)},
        "fill-specializations": [
            {"value": {"automatic-gradient": p3(bg)}},
            {"appearance": "dark", "value": "system-dark"},
        ],
        "groups": groups,
        "supported-platforms": {"circles": ["watchOS"], "squares": "shared"},
    }
    (root / "icon.json").write_text(json.dumps(doc, indent=2) + "\n")


if __name__ == "__main__":
    for name, spec in ICONS.items():
        bundle(name, *spec)
    print(f"wrote {len(ICONS)} bundles")
