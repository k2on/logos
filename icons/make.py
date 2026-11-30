#!/usr/bin/env python3
"""Writes an Icon Composer .icon bundle for each k2on/os service into this
directory, each drawn from scratch for what the service does (not the logo
of the software behind it): icon.json plus one SVG per layer, on the 1024pt
canvas so every layer sits at the centre with no position. Run it again
after changing a design; render with `glassicon <name>.icon`.

Icon Composer draws an SVG's fills only (strokes are ignored), so every
line here is a filled outline: `line()` turns a centreline into one.

An icon is a background and glass groups, front first; each group holds
layers (one SVG each) with a fill. In dark mode Icon Composer gives white
glass the background colour, so flat details drawn on white glass in the
background colour say `dark="#FFFFFF"` to turn white there."""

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


def L(body, fill="#FFFFFF", glass=True, dark=None):
    """A layer: an SVG body, its fill, whether it is glass, its dark fill."""
    return {"body": body, "fill": fill, "glass": glass, "dark": dark}


def G(*layers, shadow="neutral", shadow_opacity=0.5, translucency=0.4):
    """A glass group of layers, back to front as listed."""
    return {"layers": list(layers), "shadow": shadow, "shadow_opacity": shadow_opacity,
            "translucency": translucency}


WHITE_BG = {"linear-gradient": ["#FFFFFF", "#E4E6EC"]}
NIGHT = "#1B2338"

# name: background (a colour for an automatic gradient, or a fill), groups front first, scale
ICONS = {
    "audio": dict(  # audiobooks: headphones
        bg="#FF8A00", scale=1.06,
        groups=[
            G(L(rrect(196, 520, 164, 300, 74) + rrect(664, 520, 164, 300, 74))),
            G(L(line(arc(512, 560, 286, 180, 360), 96), "#FFD7A6"), shadow="layer-color", translucency=0.5),
        ],
    ),
    "cloud": dict(  # files: a cloud, another behind it
        bg="#0A84FF", scale=1.04,
        groups=[
            G(L(circle(372, 610, 160) + circle(560, 500, 214) + circle(728, 640, 128)
                + rrect(212, 600, 640, 170, 85))),
            G(L(circle(618, 330, 96) + circle(730, 286, 124) + circle(830, 352, 82)
                + rrect(560, 330, 330, 104, 52), "#9ACBFF"), shadow="layer-color", translucency=0.5),
        ],
    ),
    "dash": dict(  # monitoring: a rising line over bars, on night blue
        bg=NIGHT, scale=1.0,
        groups=[
            G(L(line([(236, 596), (404, 468), (546, 556), (740, 372)], 70) + circle(752, 362, 66))),
            G(L(rrect(222, 600, 150, 230, 44) + rrect(437, 480, 150, 350, 44) + rrect(652, 400, 150, 430, 44),
                "#2FD39A"), shadow="layer-color", translucency=0.3),
        ],
    ),
    "devices": dict(  # device management: a tablet behind a phone
        bg="#5E5CE6", scale=1.08,
        groups=[
            G(L(rrect(520, 360, 310, 500, 68)),
              L(rrect(632, 396, 86, 22, 11) + rrect(624, 816, 102, 14, 7), "#5E5CE6", glass=False, dark="#FFFFFF")),
            G(L(rrect(196, 236, 440, 560, 70), "#BDBCFF"),
              L(rrect(232, 272, 368, 488, 40), "#D3D2FF", glass=False, dark="#7F7DF0"),
              shadow="layer-color", translucency=0.5),
        ],
    ),
    "git": dict(  # code: a branch
        bg="#2DA44E", scale=1.08,
        groups=[
            G(L(circle(380, 290, 98) + circle(380, 734, 98) + circle(644, 370, 98))),
            G(L(seg(380, 300, 380, 724, 72) + line(cubic((644, 380), (644, 560), (380, 520), (380, 650)), 72),
                "#A6EBB8"), shadow="layer-color", translucency=0.5),
        ],
    ),
    "harken": dict(  # announcements through the speakers: a speaker and its sound
        bg="#E09A1E", scale=1.08,
        groups=[
            G(L('<path d="M206 432 Q206 404 234 404 H348 L522 262 Q546 244 546 274 V750 Q546 780 522 762 '
                'L348 620 H234 Q206 620 206 592 Z"/>')),
            G(L(line(arc(560, 512, 140, -38, 38, 40), 62) + line(arc(560, 512, 250, -40, 40, 48), 62), "#FFE2A8"),
              shadow="layer-color", translucency=0.5),
        ],
    ),
    "headscale": dict(  # VPN: a padlock in front of a globe
        bg="#1E5BD8", scale=1.0,
        groups=[
            G(L(line(arc(708, 618, 86, 180, 360, 40), 64)
                + '<path fill-rule="evenodd" d="M630 604 H786 Q842 604 842 660 V800 Q842 856 786 856 H630 '
                'Q574 856 574 800 V660 Q574 604 630 604 Z M708 680 A34 34 0 0 0 690 744 L682 790 H734 '
                'L726 744 A34 34 0 0 0 708 680 Z"/>'),
              shadow_opacity=0.7, translucency=0.2),
            G(L(line(arc(456, 444, 270, 0, 360, 96), 58)
                + line(cubic((456, 174), (316, 290), (316, 598), (456, 714)), 58)
                + line(cubic((456, 174), (596, 290), (596, 598), (456, 714)), 58)
                + seg(196, 356, 716, 356, 58) + seg(196, 532, 716, 532, 58)), translucency=0.4),
            G(L(circle(456, 444, 270), "#7FB8FF"), shadow="layer-color", translucency=0.5),
        ],
    ),
    "home": dict(  # smart home: a house
        bg="#18A0FB", scale=1.06,
        groups=[
            G(L('<path d="M512 212 Q530 212 546 226 L820 470 Q836 486 836 510 V760 Q836 812 784 812 H240 '
                'Q188 812 188 760 V510 Q188 486 204 470 L478 226 Q494 212 512 212 Z"/>'),
              L(rrect(446, 586, 132, 226, 40), "#18A0FB", glass=False, dark="#0B4F8A")),
            G(L(rrect(640, 250, 84, 180, 30), "#A8DCFF"), shadow="layer-color", translucency=0.5),
        ],
    ),
    "keys": dict(  # people's age keys: a gold key on night blue
        bg=NIGHT, scale=1.0,
        groups=[
            G(L('<path fill-rule="evenodd" d="M380 196 A190 190 0 1 1 380 576 A190 190 0 1 1 380 196 Z '
                'M380 318 A68 68 0 1 0 380 454 A68 68 0 1 0 380 318 Z"/>'
                + seg(500, 520, 800, 820, 100) + seg(712, 732, 800, 644, 86) + seg(612, 632, 686, 558, 86),
                "#FFC23D"), shadow="layer-color", shadow_opacity=0.6, translucency=0.2),
        ],
    ),
    "mail": dict(  # mail: a letter rising out of its envelope
        bg="#3D7BF7", scale=1.06,
        groups=[
            G(L('<path d="M196 430 L512 630 L828 430 V734 Q828 812 750 812 H274 Q196 812 196 734 Z"/>')),
            G(L(rrect(290, 206, 444, 420, 40), "#DCE8FF"),
              L(seg(370, 300, 654, 300, 34) + seg(370, 372, 654, 372, 34) + seg(370, 444, 560, 444, 34),
                "#8FB3F9", glass=False),
              shadow="layer-color", translucency=0.5),
        ],
    ),
    "money": dict(  # budget: a coin
        bg="#805AD5", scale=1.06,
        groups=[
            G(L(line(cubic((624, 404), (604, 330), (420, 326), (420, 428))
                     + cubic((420, 428), (420, 528), (624, 494), (624, 600))[1:]
                     + cubic((624, 600), (624, 708), (412, 704), (398, 624))[1:], 76)
                + seg(512, 268, 512, 756, 62))),
            G(L(circle(512, 512, 320), "#F2CC5E"), shadow="layer-color", translucency=0.5),
        ],
    ),
    "pass": dict(  # passwords: a keyhole in front of a shield
        bg="#175DDC", scale=1.06,
        groups=[
            G(L('<path d="M512 404 A74 74 0 0 0 470 540 L448 664 H576 L554 540 A74 74 0 0 0 512 404 Z"/>',
                "#175DDC", dark="#FFFFFF"), shadow_opacity=0.4, translucency=0.2),
            G(L('<path d="M512 190 L796 296 V512 C796 676 672 794 512 840 C352 794 228 676 228 512 V296 Z"/>')),
        ],
    ),
    "photos": dict(  # photos: a picture in front of another
        bg="#F2545B", scale=1.04,
        groups=[
            G(L('<path fill-rule="evenodd" d="M300 330 H780 Q840 330 840 390 V760 Q840 820 780 820 H300 '
                'Q240 820 240 760 V390 Q240 330 300 330 Z M300 760 L456 556 Q472 536 488 556 L580 676 '
                'L640 604 Q656 586 672 604 L780 760 Z M690 420 A54 54 0 1 0 690 528 A54 54 0 1 0 690 420 Z"/>')),
            G(L('<rect x="214" y="230" width="560" height="460" rx="64" transform="rotate(-9 494 460)"/>',
                "#FFC2A6"), shadow="layer-color", translucency=0.5),
        ],
    ),
    "radicale": dict(  # calendar: a page of days, today in front
        bg="#F0453F", scale=1.04,
        groups=[
            G(L(rrect(590, 620, 130, 120, 32), "#F0453F", dark="#F0453F"), shadow_opacity=0.6, translucency=0.2),
            G(L(rrect(214, 236, 596, 584, 86)),
              L('<path d="M214 322 Q214 236 300 236 H724 Q810 236 810 322 V392 H214 Z"/>', "#F0453F",
                glass=False, dark="#FFFFFF"),
              L("".join(rrect(304 + 143 * c, 466 + 154 * r, 130, 120, 32)
                        for r in range(2) for c in range(3) if (r, c) != (1, 2)), "#FBD2CF", glass=False,
                dark="#FFFFFF")),
        ],
    ),
    "sivrad": dict(  # the assistant: a sparkle
        bg="#8E4EC6", scale=1.06,
        groups=[
            G(L(star(486, 540, 300, 0.18))),
            G(L(star(752, 300, 104, 0.2), "#E3C8FF"), shadow="layer-color", translucency=0.5),
        ],
    ),
    "waka": dict(  # time tracking: a stopwatch
        bg="#0FA3B1", scale=1.0,
        groups=[
            G(L(seg(512, 566, 640, 420, 84) + circle(512, 566, 74) + rrect(424, 146, 176, 92, 40)
                + rrect(480, 214, 64, 90, 16) + seg(722, 356, 790, 288, 64))),
            G(L(circle(512, 566, 318), "#9BE7EE"), shadow="layer-color", translucency=0.5),
        ],
    ),
    "webdav": dict(  # contacts: a person on a card
        bg="#F76B15", scale=1.06,
        groups=[
            G(L(circle(366, 452, 74) + '<path d="M246 664 Q246 556 366 556 Q486 556 486 664 Z"/>'
                + seg(566, 440, 744, 440, 44) + seg(566, 526, 744, 526, 44) + seg(566, 612, 680, 612, 44),
                "#F76B15", dark="#FFFFFF"), shadow_opacity=0.35, translucency=0.2),
            G(L(rrect(180, 276, 664, 472, 80))),
        ],
    ),
}


def fill_json(fill):
    if isinstance(fill, dict):  # a linear gradient, top to bottom
        a, b = fill["linear-gradient"]
        return {"linear-gradient": [p3(a), p3(b)],
                "orientation": {"start": {"x": 0.5, "y": 0}, "stop": {"x": 0.5, "y": 1}}}
    return {"automatic-gradient": p3(fill)}


def bundle(name, bg, groups, scale=1.0):
    # In dark, white glass on a coloured background takes that colour (white
    # on night blue stays white): said explicitly, so it doesn't depend on
    # Icon Composer's own adaptation.
    adapt = isinstance(bg, str) and bg != NIGHT
    root = HERE / f"{name}.icon"
    shutil.rmtree(root, ignore_errors=True)
    (root / "Assets").mkdir(parents=True)
    doc_groups = []
    for gi, g in enumerate(groups):
        layers = []
        for li, l in enumerate(g["layers"]):
            file = f"g{gi}l{li}.svg"
            (root / "Assets" / file).write_text(svg(l["body"]))
            entry = {"image-name": file, "name": file.removesuffix(".svg")}
            solid = {"solid": p3(l["fill"])}
            dark = l["dark"] or (bg if adapt and l["glass"] and l["fill"] == "#FFFFFF" else None)
            if dark:
                entry["fill-specializations"] = [
                    {"value": solid},
                    {"appearance": "dark", "value": {"solid": p3(dark)}},
                ]
            else:
                entry["fill"] = solid
            if not l["glass"]:
                entry["glass"] = False
            layers.append(entry)
        # The document lists layers front first.
        layers.reverse()
        group = {
            "name": f"Group {gi + 1}",
            "layers": layers,
            "shadow": {"kind": g["shadow"], "opacity": g["shadow_opacity"]},
            "translucency": {"enabled": True, "value": g["translucency"]},
        }
        if scale != 1.0:
            group["position"] = {"scale": scale, "translation-in-points": [0, 0]}
        doc_groups.append(group)
    doc = {
        "fill-specializations": [
            {"value": fill_json(bg)},
            {"appearance": "dark", "value": "system-dark"},
        ],
        "groups": doc_groups,
        "supported-platforms": {"circles": ["watchOS"], "squares": "shared"},
    }
    (root / "icon.json").write_text(json.dumps(doc, indent=2) + "\n")


if __name__ == "__main__":
    for path in HERE.glob("*.icon"):
        if path.stem not in ICONS:
            shutil.rmtree(path)
    for name, spec in ICONS.items():
        bundle(name, **spec)
    print(f"wrote {len(ICONS)} bundles")
