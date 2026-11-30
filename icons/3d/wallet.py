"""Budget (money): a stitched leather wallet with cards and a note in it;
the cards rise out as it opens."""

import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(__file__))
import studio  # noqa: E402

scene = studio.reset()
leather = studio.grain(studio.material("leather", "#9A4E22", roughness=0.55, coat=0.15))
leather_dark = studio.grain(studio.material("leather-dark", "#6E3415", roughness=0.6))
stitch = studio.material("stitch", "#F2D9B0", roughness=0.7)
gold = studio.material("gold", "#F2C14E", metallic=1.0, roughness=0.2)
note = studio.material("note", "#7FCB8E", roughness=0.7)


def rounded_box(name, size, location, bevel, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(scale=True)
    studio.smooth(obj, bevel=bevel, segments=6)
    studio.assign(obj, mat)
    return obj


def stitches(points, mat, length=0.08, radius=0.012):
    """Short capsules along a path, every other gap."""
    for (x0, y0, z0), (x1, y1, z1) in zip(points, points[1:]):
        steps = int(math.dist((x0, y0, z0), (x1, y1, z1)) / (length * 1.8))
        for i in range(steps):
            t = (i + 0.5) / steps
            bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=radius, depth=length,
                                                location=(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, z0 + (z1 - z0) * t))
            c = bpy.context.active_object
            c.rotation_euler = (0, math.atan2(math.hypot(x1 - x0, y1 - y0), z1 - z0), math.atan2(y1 - y0, x1 - x0))
            studio.assign(c, mat)


# The wallet stands upright, its face to us. Back half, then what's inside, then the front.
back = rounded_box("back", (3.4, 0.22, 2.4), (0, 0.18, 1.2), 0.1, leather_dark)

cards = bpy.data.objects.new("cards", None)
scene.collection.objects.link(cards)
for i, (colour, dx, dz) in enumerate([("#3B82F6", -0.55, 0.0), ("#F43F5E", -0.15, 0.12), ("#FACC15", 0.3, 0.05)]):
    card = rounded_box(f"card{i}", (1.5, 0.03, 1.0), (dx, 0.06 - i * 0.03, 2.05 + dz), 0.06,
                       studio.material(f"card{i}", colour, roughness=0.25, coat=0.6))
    card.parent = cards
bill = rounded_box("note", (2.6, 0.02, 1.0), (0.2, 0.1, 2.1), 0.02, note)
bill.rotation_euler = (0, math.radians(-6), 0)
studio.eased(cards, "location", [(1, -0.35), (16, -0.35), (34, 0.25), (54, 0.25), (72, -0.35)], index=2)

front = rounded_box("front", (3.4, 0.22, 2.0), (0, -0.12, 1.0), 0.1, leather)
stitches([(-1.58, -0.24, 0.12), (-1.58, -0.24, 1.88), (1.58, -0.24, 1.88), (1.58, -0.24, 0.12), (-1.58, -0.24, 0.12)], stitch)

# The tab: from the back, round the right edge, snapped onto the front.
tab_pivot = bpy.data.objects.new("tab-pivot", None)
scene.collection.objects.link(tab_pivot)
tab_pivot.location = (1.72, -0.1, 1.05)
tab = rounded_box("tab", (1.0, 0.1, 0.8), (0, 0, 0), 0.09, leather_dark)
tab.parent = tab_pivot
tab.location = (-0.42, -0.2, 0)
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.15, depth=0.08, location=(0, 0, 0),
                                    rotation=(math.radians(90), 0, 0))
snap = bpy.context.active_object
studio.smooth(snap, bevel=0.03, segments=3)
studio.assign(snap, gold)
snap.parent = tab_pivot
snap.location = (-0.62, -0.28, 0)
# Opens (swings out round the edge) before the cards rise, closes after.
studio.eased(tab_pivot, "rotation_euler", [(1, 0.0), (6, 0.0), (18, math.radians(140)), (58, math.radians(140)), (70, 0.0)], index=2)

studio.shadow_catcher(scene)
studio.studio(scene)
studio.camera(scene, target=(0, 0, 1.45), distance=16, tilt=12, ortho=4.6)
studio.render(scene, icon_frame=1)
