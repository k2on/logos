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


# --- illustration helpers -----------------------------------------------


def grad(gid, *stops, x1=0, y1=0, x2=0, y2=1):
    """A linear gradient (top to bottom by default) over the shape's box."""
    n = len(stops) - 1
    st = "".join(f'<stop offset="{i / n:.3f}" stop-color="{c}"/>' for i, c in enumerate(stops))
    return f'<linearGradient id="{gid}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">{st}</linearGradient>'


def rgrad(gid, *stops, cx=0.5, cy=0.5, r=0.5):
    n = len(stops) - 1
    st = "".join(f'<stop offset="{i / n:.3f}" stop-color="{c}"/>' for i, c in enumerate(stops))
    return f'<radialGradient id="{gid}" cx="{cx}" cy="{cy}" r="{r}">{st}</radialGradient>'


def defs(*items):
    return "<defs>" + "".join(items) + "</defs>"


def paint(shapes, colour):
    """Shapes (SVG elements without fill) all in one colour or gradient url."""
    return f'<g fill="{colour}">{shapes}</g>'


def ring(cx, cy, r_out, r_in):
    return (f'<path fill-rule="evenodd" d="M{cx - r_out} {cy} A{r_out} {r_out} 0 1 0 {cx + r_out} {cy} '
            f'A{r_out} {r_out} 0 1 0 {cx - r_out} {cy} Z M{cx - r_in} {cy} A{r_in} {r_in} 0 1 0 {cx + r_in} {cy} '
            f'A{r_in} {r_in} 0 1 0 {cx - r_in} {cy} Z"/>')


def ticks(cx, cy, r, count, major_every, major=(46, 14), minor=(20, 6)):
    """Dial marks inside radius r: every `major_every`th long and thick."""
    out = []
    for i in range(count):
        length, width = major if i % major_every == 0 else minor
        a = 360 * i / count
        out.append(f'<rect x="{-width / 2}" y="{-r}" width="{width}" height="{length}" rx="{width / 2}" '
                   f'transform="translate({cx} {cy}) rotate({a:.2f})"/>')
    return "".join(out)


def dots_in(inside, x0, y0, x1, y1, step, r):
    """A grid of dots, staggered, kept where inside(x, y) holds."""
    out = []
    row = 0
    y = y0
    while y <= y1:
        x = x0 + (step / 2 if row % 2 else 0)
        while x <= x1:
            if inside(x, y):
                out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}"/>')
            x += step
        y += step * 0.866
        row += 1
    return "".join(out)


def smooth(pts, n=16):
    """A Catmull-Rom curve through pts."""
    out = []
    p = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(1, len(p) - 2):
        for k in range(n):
            t = k / n
            out.append(tuple(
                0.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (-a + 3 * b - 3 * c + d) * t ** 3)
                for a, b, c, d in zip(p[i - 1], p[i], p[i + 1], p[i + 2])))
    out.append(pts[-1])
    return out


def at(x, y, scale, body):
    """`body` (drawn about 512,512) moved to x,y and scaled."""
    return f'<g transform="translate({x} {y}) scale({scale}) translate(-512 -512)">{body}</g>'


DOLLAR = (line(cubic((624, 404), (604, 330), (420, 326), (420, 428))
               + cubic((420, 428), (420, 528), (624, 494), (624, 600))[1:]
               + cubic((624, 600), (624, 708), (412, 704), (398, 624))[1:], 76)
          + seg(512, 268, 512, 756, 62))


# --- the icons ----------------------------------------------------------


def L(body, fill="#FFFFFF", glass=True, dark=None):
    """A layer: an SVG body, its fill (None: the artwork keeps its own
    colours and gradients), whether it is glass, its dark fill."""
    return {"body": body, "fill": fill, "glass": glass, "dark": dark}


def G(*layers, shadow="neutral", shadow_opacity=0.5, translucency=0.4):
    """A glass group of layers, back to front as listed."""
    return {"layers": list(layers), "shadow": shadow, "shadow_opacity": shadow_opacity,
            "translucency": translucency}


WHITE_BG = {"linear-gradient": ["#FFFFFF", "#E4E6EC"]}
NIGHT = "#1B2338"

# name: background (a colour for an automatic gradient, or a fill), groups front first, scale
ICONS = {
    "audio": dict(  # audiobooks: headphones, illustrated
        bg="#FF8A00", scale=1.04,
        groups=[
            G(L(defs(grad("cup", "#FFFFFF", "#F2E4D4"))
                + '<g fill="url(#cup)">' + rrect(190, 516, 170, 304, 78) + rrect(664, 516, 170, 304, 78) + "</g>", None),
              L(paint(rrect(318, 548, 58, 240, 29) + rrect(648, 548, 58, 240, 29), "#3A3F47"), None, glass=False)),
            G(L(defs(grad("band", "#FFE7C6", "#FFC27A"))
                + paint(line(arc(512, 560, 290, 180, 360), 100), "url(#band)")
                + paint(line(arc(512, 560, 290, 214, 326, 40), 54), "#3A3F47"), None),
              shadow="layer-color", translucency=0.3),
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
    "dash": dict(  # monitoring: an analytics panel, illustrated
        bg=NIGHT, scale=1.0,
        groups=[
            G(L(line(smooth([(236, 640), (330, 596), (420, 630), (510, 520), (600, 560), (690, 432), (780, 388)]), 30)
                + circle(780, 388, 30)), shadow_opacity=0.5, translucency=0.1),
            G(L(defs(grad("panel", "#33405F", "#1E2740")) + '<rect x="176" y="232" width="672" height="560" rx="76" fill="url(#panel)"/>', None),
              L(defs('<linearGradient id="area" x1="0" y1="0" x2="0" y2="1">'
                     '<stop offset="0" stop-color="#2FD39A" stop-opacity="0.75"/>'
                     '<stop offset="1" stop-color="#2FD39A" stop-opacity="0"/></linearGradient>',
                     rgrad("halo", "#5BFFC0", "#2FD39A00", r=0.5))
                + paint(rrect(236, 470, 552, 4, 2) + rrect(236, 560, 552, 4, 2) + rrect(236, 650, 552, 4, 2), "#3E4B6C")
                + '<path fill="url(#area)" d="M' + " L".join(f"{x:.1f} {y:.1f}" for x, y in smooth(
                    [(236, 640), (330, 596), (420, 630), (510, 520), (600, 560), (690, 432), (780, 388)]))
                + ' L780 732 L236 732 Z"/>'
                + '<circle cx="780" cy="388" r="78" fill="url(#halo)"/>'
                + paint(rrect(236, 290, 150, 44, 22), "#2FD39A") + paint(rrect(404, 290, 96, 44, 22), "#56627F"),
                None, glass=False),
              shadow_opacity=0.6, translucency=0.1),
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
    "harken": dict(  # announcements through the speakers: a smart speaker, illustrated
        bg="#E09A1E", scale=1.0,
        groups=[
            G(L(defs(grad("body", "#4A505A", "#1C1F24"), rgrad("glow", "#9DF3FF", "#6C7CFF", "#6C7CFF00", r=0.5))
                + '<rect x="330" y="236" width="364" height="610" rx="182" fill="url(#body)"/>', None),
              L(paint(dots_in(lambda x, y: ((x - 512) / 158) ** 2 + (max(0, abs(y - 541) - 123) / 158) ** 2 < 1,
                              360, 300, 664, 800, 30, 8), "#5A616C")
                + '<ellipse cx="512" cy="292" rx="132" ry="30" fill="url(#glow)"/>'
                + defs(rgrad("glow", "#BDF8FF", "#7F8CFF", "#7F8CFF00", r=0.5)), None, glass=False),
              shadow_opacity=0.6, translucency=0.1),
            G(L(line(arc(512, 560, 250, -34, 34, 40), 52) + line(arc(512, 560, 340, -28, 28, 48), 52)
                + line(arc(512, 560, 250, 146, 214, 40), 52) + line(arc(512, 560, 340, 152, 208, 48), 52), "#FFE8B8"),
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
    "home": dict(  # smart home: a house with its lights on, illustrated
        bg="#18A0FB", scale=1.0,
        groups=[
            G(L(defs(grad("roof", "#FF8A6B", "#E8553A"))
                + '<path fill="url(#roof)" d="M484 214 Q512 190 540 214 L846 470 Q868 492 840 508 H184 Q156 492 178 470 Z"/>'
                + '<rect x="664" y="236" width="76" height="160" rx="18" fill="url(#roof)"/>', None),
              shadow_opacity=0.45, translucency=0.15),
            G(L(rrect(230, 470, 564, 352, 40)),
              L(defs(grad("win", "#FFF1A8", "#FFB347"), grad("door", "#C98A54", "#8E5428"))
                + '<rect x="290" y="560" width="132" height="116" rx="18" fill="url(#win)"/>'
                + '<rect x="602" y="560" width="132" height="116" rx="18" fill="url(#win)"/>'
                + paint(rrect(353, 560, 6, 116, 3) + rrect(290, 615, 132, 6, 3)
                        + rrect(665, 560, 6, 116, 3) + rrect(602, 615, 132, 6, 3), "#FFFFFF")
                + '<rect x="452" y="626" width="120" height="196" rx="24" fill="url(#door)"/>'
                + '<circle cx="548" cy="730" r="11" fill="#FFD34D"/>', None, glass=False)),
        ],
    ),
    "keys": dict(  # people's age keys: a key on a ring with a tag, illustrated
        bg=NIGHT, scale=1.0,
        groups=[
            G(L(defs(grad("gold", "#FFE07A", "#F0A81C"))
                + '<path fill="url(#gold)" fill-rule="evenodd" d="M450 270 A172 172 0 1 1 450 614 A172 172 0 1 1 450 270 Z '
                'M450 382 A60 60 0 1 0 450 502 A60 60 0 1 0 450 382 Z"/>'
                + paint(seg(560, 552, 830, 822, 94) + seg(752, 744, 830, 666, 78) + seg(662, 654, 728, 588, 78), "url(#gold)"), None),
              L(paint(ring(450, 442, 136, 120) + seg(612, 604, 792, 784, 14), "#D9961A"), None, glass=False),
              shadow="layer-color", shadow_opacity=0.6, translucency=0.1),
            G(L(defs(grad("tag", "#7CC4FF", "#2F86F0"), grad("steel", "#F4F7FB", "#9AA6B8"))
                + '<rect x="166" y="400" width="210" height="300" rx="54" transform="rotate(-16 271 550)" fill="url(#tag)"/>'
                + '<g fill="url(#steel)">' + ring(312, 312, 128, 102) + "</g>", None),
              L('<circle cx="246" cy="462" r="26" fill="' + NIGHT + '"/>'
                + paint(rrect(218, 560, 118, 18, 9) + rrect(226, 604, 86, 18, 9), "#BFE2FF"), None, glass=False),
              shadow="layer-color", translucency=0.15),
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
    "money": dict(  # budget: coins, stacked and in front, illustrated
        bg="#805AD5", scale=1.0,
        groups=[
            G(L(defs(rgrad("face", "#FFF1A8", "#FFD24A", "#E9A11E", cx=0.38, cy=0.32, r=0.75))
                + '<circle cx="604" cy="372" r="236" fill="url(#face)"/>', None),
              L(paint(ring(604, 372, 236, 204), "#E2A021")
                + paint(at(604, 372, 0.58, DOLLAR), "#C98512"), None, glass=False),
              shadow_opacity=0.55, translucency=0.1),
            G(L(defs(grad("band", "#E7B22E", "#A8730C"), grad("top", "#FFE27A", "#F0B52C"))
                + "".join(
                    f'<rect x="168" y="{y}" width="460" height="56" fill="url(#band)"/>'
                    f'<ellipse cx="398" cy="{y + 56}" rx="230" ry="66" fill="url(#band)"/>'
                    f'<ellipse cx="398" cy="{y}" rx="230" ry="66" fill="url(#top)"/>'
                    for y in (694, 628, 562, 496))
                + paint("".join(rrect(186 + 30 * i, y + 12, 10, 48, 5)
                                for y in (694, 628, 562, 496) for i in range(15)), "#C4880F"), None),
              shadow="layer-color", translucency=0.15),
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
    "photos": dict(  # photos: a framed landscape in front of another print, illustrated
        bg="#F2545B", scale=1.0,
        groups=[
            G(L(rrect(232, 292, 600, 540, 56)),
              L(defs(grad("sky", "#6FC0FF", "#D6EEFF"), grad("hill", "#46C887", "#2A9A62"), grad("lake", "#7CC9FF", "#3D9BE0"))
                + '<rect x="276" y="336" width="512" height="372" rx="26" fill="url(#sky)"/>'
                + '<circle cx="684" cy="430" r="46" fill="#FFD34D"/>'
                + '<path fill="#8E8FE0" d="M276 610 L404 470 Q414 460 424 470 L520 566 L590 504 Q600 496 610 504 L788 640 V708 H276 Z"/>'
                + '<path fill="url(#hill)" d="M276 650 Q400 586 520 628 T788 612 V708 H276 Z"/>'
                + '<path fill="url(#lake)" d="M276 690 Q520 664 788 690 V682 Q788 708 762 708 H302 Q276 708 276 682 Z"/>',
                None, glass=False)),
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
    "waka": dict(  # time tracking: a stopwatch, illustrated
        bg="#0FA3B1", scale=1.0,
        groups=[
            G(L(paint(seg(512, 572, 512, 382, 26), "#1E3A44")
                + paint(seg(478, 621, 662, 357, 16) + circle(512, 572, 30), "#FF3B30")
                + paint(circle(512, 572, 11), "#FFFFFF"), None),
              shadow_opacity=0.4, translucency=0.05),
            G(L(defs(grad("face", "#FFFFFF", "#D9E8EC")) + '<circle cx="512" cy="572" r="292" fill="url(#face)"/>', None),
              L(paint(ticks(512, 572, 268, 60, 5), "#2B4A55")
                + paint(ring(512, 700, 62, 52) + seg(512, 700, 538, 662, 10), "#8FA6AD"), None, glass=False),
              translucency=0.1),
            G(L(defs(grad("metal", "#F2FDFE", "#6CCBD4"), grad("crown", "#E4F8FA", "#7FD0D8"))
                + '<circle cx="512" cy="572" r="334" fill="url(#metal)"/>'
                + paint(rrect(442, 140, 140, 84, 28) + rrect(484, 212, 56, 72, 14) + seg(730, 348, 792, 286, 62), "url(#crown)")
                + paint("".join(rrect(462 + 20 * i, 152, 8, 60, 4) for i in range(5)), "#5DBBC5"), None),
              shadow="layer-color", translucency=0.2),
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
            solid = {"solid": p3(l["fill"])} if l["fill"] else None
            dark = l["dark"] or (bg if adapt and l["glass"] and l["fill"] == "#FFFFFF" else None)
            if not solid:
                pass  # artwork: the SVG keeps its own colours
            elif dark:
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
