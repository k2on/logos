#!/usr/bin/env python3
"""Writes an Icon Composer .icon bundle for each k2on/os service into this
directory, each drawn from scratch for what the service does (not the
logo of the software behind it): icon.json plus one SVG per layer (on the 1024pt canvas, so every
layer sits at the centre with no position). Run it again after changing a
design; render with `glassicon <name>.icon`.

Each icon has a coloured background and up to two glass groups: `back`,
tinted shapes behind, and `front`, the white glyph. `detail` layers are
drawn flat on top of the front glass (glass: false)."""

import json
import pathlib
import shutil

HERE = pathlib.Path(__file__).resolve().parent


def svg(body):
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" '
        f'viewBox="0 0 1024 1024" fill="#fff" stroke="#fff">{body}</svg>\n'
    )


def stroke(d, w=64, extra=""):
    return f'<path d="{d}" fill="none" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round" {extra}/>'


def p3(hex_colour, a=1.0):
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))
    return f"srgb:{r:.5f},{g:.5f},{b:.5f},{a:.5f}"


# name: (background, back shapes or None, back colour, front glyph, detail or None, detail colour)
ICONS = {
    "audio": (  # audiobooks: headphones
        "#FF8A00",
        None, None,
        stroke("M292 600 V540 A220 220 0 0 1 732 540 V600", 60)
        + '<rect x="250" y="560" width="130" height="230" rx="56"/>'
        + '<rect x="644" y="560" width="130" height="230" rx="56"/>',
        None, None,
    ),
    "cloud": (  # files: a cloud
        "#0A84FF",
        None, None,
        '<circle cx="405" cy="560" r="138"/><circle cx="575" cy="470" r="180"/>'
        '<circle cx="715" cy="590" r="112"/><rect x="300" y="560" width="480" height="140" rx="70"/>',
        None, None,
    ),
    "dash": (  # monitoring: a gauge on a panel
        "#14A38B",
        '<rect x="230" y="250" width="564" height="524" rx="90"/>', "#7DE0CE",
        stroke("M330 640 A182 182 0 0 1 694 640", 58)
        + stroke("M512 640 L622 500", 50)
        + '<circle cx="512" cy="640" r="46"/>',
        None, None,
    ),
    "devices": (  # device management: a tablet behind a phone
        "#5E5CE6",
        '<rect x="214" y="250" width="420" height="540" rx="64"/>', "#B9B8FF",
        '<rect x="520" y="370" width="290" height="470" rx="62"/>',
        '<rect x="625" y="400" width="80" height="18" rx="9"/>', "#5E5CE6",
    ),
    "git": (  # code: a branch
        "#2DA44E",
        None, None,
        stroke("M392 330 V700", 60)
        + stroke("M632 400 C632 560 392 520 392 640", 60)
        + '<circle cx="392" cy="300" r="78"/><circle cx="392" cy="724" r="78"/><circle cx="632" cy="380" r="78"/>',
        None, None,
    ),
    "harken": (  # announcements through the speakers: a speaker and its sound
        "#E09A1E",
        None, None,
        '<path d="M250 420 H360 L540 280 V744 L360 604 H250 Q220 604 220 574 V450 Q220 420 250 420 Z"/>'
        + stroke("M630 420 Q690 512 630 604", 54)
        + stroke("M720 340 Q830 512 720 684", 54),
        None, None,
    ),
    "headscale": (  # VPN: a globe behind a padlock
        "#2E6F95",
        '<circle cx="452" cy="452" r="238"/>', "#9FD3F0",
        stroke("M452 214 C352 300 352 604 452 690 M452 214 C552 300 552 604 452 690", 34)
        + stroke("M228 380 H676 M228 524 H676", 34)
        + stroke("M612 610 V570 A70 70 0 0 1 752 570 V610", 46)
        + '<rect x="572" y="600" width="220" height="190" rx="40"/>',
        None, None,
    ),
    "home": (  # smart home: a house
        "#18A0FB",
        None, None,
        '<path d="M512 236 L800 492 Q812 503 812 520 V752 Q812 790 774 790 H250 Q212 790 212 752 V520 Q212 503 224 492 Z"/>',
        '<rect x="452" y="590" width="120" height="200" rx="30"/>', "#18A0FB",
    ),
    "keys": (  # people's age keys: a key
        "#F2B705",
        None, None,
        '<path fill-rule="evenodd" d="M380 250 A170 170 0 1 1 380 590 A170 170 0 1 1 380 250 Z '
        'M380 360 A60 60 0 1 0 380 480 A60 60 0 1 0 380 360 Z"/>'
        + stroke("M520 520 L780 780", 76)
        + stroke("M700 700 L760 640 M620 620 L680 560", 64),
        None, None,
    ),
    "mail": (  # mail: a letter rising out of its envelope
        "#3D7BF7",
        '<rect x="300" y="226" width="424" height="400" rx="36"/>', "#DCE8FF",
        '<path d="M214 430 L512 618 L810 430 V720 Q810 790 740 790 H284 Q214 790 214 720 Z"/>',
        None, None,
    ),
    "money": (  # budget: a coin
        "#805AD5",
        '<circle cx="512" cy="512" r="300"/>', "#E7C35A",
        stroke("M612 410 C590 350 430 345 430 432 C430 520 612 500 612 594 C612 690 420 686 404 614", 62)
        + stroke("M512 280 V744", 52),
        None, None,
    ),
    "pass": (  # passwords: a shield with a keyhole
        "#175DDC",
        None, None,
        '<path fill-rule="evenodd" d="M512 214 L776 312 V512 C776 662 662 770 512 812 C362 770 248 662 248 512 V312 Z '
        'M512 410 A66 66 0 0 0 476 532 L456 640 H568 L548 532 A66 66 0 0 0 512 410 Z"/>',
        None, None,
    ),
    "photos": (  # photos: a picture
        "#F2545B",
        '<rect x="214" y="264" width="596" height="496" rx="80"/>', "#FFB3B6",
        '<path d="M258 716 L432 486 Q446 468 460 486 L560 616 L628 536 Q642 520 656 536 L768 716 Z"/>'
        '<circle cx="650" cy="398" r="62"/>',
        None, None,
    ),
    "radicale": (  # calendar: a calendar page
        "#E5484D",
        None, None,
        '<rect x="234" y="270" width="556" height="520" rx="70"/>',
        '<path d="M234 340 Q234 270 304 270 H720 Q790 270 790 340 V410 H234 Z"/>'
        + "".join(
            f'<circle cx="{x}" cy="{y}" r="30"/>'
            for y in (510, 610, 700)
            for x in (360, 470, 580, 690)
            if not (y == 700 and x == 690)
        ),
        "#E5484D",
    ),
    "sivrad": (  # the assistant: a sparkle
        "#8E4EC6",
        '<path d="M760 236 C768 300 790 322 854 330 C790 338 768 360 760 424 C752 360 730 338 666 330 C730 322 752 300 760 236 Z"/>',
        "#E3C8FF",
        '<path d="M470 236 C500 440 556 496 760 526 C556 556 500 612 470 816 C440 612 384 556 180 526 C384 496 440 440 470 236 Z"/>',
        None, None,
    ),
    "waka": (  # time tracking: a clock
        "#0FA3B1",
        '<circle cx="512" cy="512" r="300"/>', "#9BE7EE",
        stroke("M512 512 V320", 58) + stroke("M512 512 L640 600", 58) + '<circle cx="512" cy="512" r="44"/>',
        None, None,
    ),
    "webdav": (  # contacts: a person's card
        "#F76B15",
        None, None,
        '<rect x="200" y="290" width="624" height="444" rx="72"/>',
        '<circle cx="372" cy="460" r="66"/>'
        '<path d="M262 650 Q262 556 372 556 Q482 556 482 650 Z"/>'
        + stroke("M560 450 H720 M560 530 H720 M560 610 H660", 40),
        "#F76B15",
    ),
}


def lighter(hex_colour, t):
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return "#" + "".join(f"{round(c + (255 - c) * t):02X}" for c in (r, g, b))


def bundle(name, bg, back, back_colour, front, detail, detail_colour):
    root = HERE / f"{name}.icon"
    shutil.rmtree(root, ignore_errors=True)
    (root / "Assets").mkdir(parents=True)

    def layer(file, body, fill, glass=True):
        (root / "Assets" / file).write_text(svg(body))
        entry = {"image-name": file, "name": file.removesuffix(".svg"), "fill": {"solid": p3(fill)}}
        if not glass:
            entry["glass"] = False
        return entry

    groups = []
    front_layers = []
    if detail:
        front_layers.append(layer("detail.svg", detail, detail_colour, glass=False))
    front_layers.append(layer("glyph.svg", front, "#FFFFFF"))
    groups.append({
        "name": "Glyph",
        "layers": front_layers,
        "shadow": {"kind": "neutral", "opacity": 0.5},
        "translucency": {"enabled": True, "value": 0.4},
    })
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
