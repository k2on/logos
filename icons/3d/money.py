"""Budget: a stack of gold coins with one standing in front, its face
embossed with a dollar sign."""

import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(__file__))
import studio  # noqa: E402

scene = studio.reset()
gold = studio.material("gold", "#F7C548", metallic=1.0, roughness=0.22)
gold_dark = studio.material("gold-dark", "#E0A62A", metallic=1.0, roughness=0.3)


def coin(location, rotation=(0, 0, 0), radius=1.0, depth=0.18, ridges=True):
    bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=radius, depth=depth, location=location, rotation=rotation)
    c = bpy.context.active_object
    studio.smooth(c, bevel=0.035, segments=3)
    studio.assign(c, gold)
    if ridges:
        # Reeded edge: thin ribs around the rim.
        for i in range(90):
            a = 2 * math.pi * i / 90
            bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
            r = bpy.context.active_object
            r.scale = (0.018, 0.03, depth * 0.36)
            r.location = (radius * math.cos(a), radius * math.sin(a), 0)
            r.rotation_euler = (0, 0, a)
            studio.assign(r, gold_dark)
            r.parent = c
    return c


# The stack, lying flat, slightly irregular.
for i, (dx, dy, rz) in enumerate([(0, 0, 0), (0.05, -0.03, 0.4), (-0.04, 0.02, 0.9), (0.03, 0.04, 1.3)]):
    coin((-0.55 + dx, 0.35 + dy, 0.09 + i * 0.2), (0, 0, rz))

# The coin in front, standing up and turned slightly toward the light.
front = coin((0.55, -0.35, 1.05), (math.radians(90), 0, math.radians(-12)), radius=1.0, depth=0.2)
# Its face: a raised inner disc and a raised dollar sign (text).
bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=0.82, depth=0.04, location=(0, -0.1, 0), rotation=(math.radians(90), 0, 0))
face = bpy.context.active_object
studio.smooth(face, bevel=0.012, segments=2)
studio.assign(face, gold_dark)
face.parent = front
face.location = (0, 0, 0.1)
face.rotation_euler = (0, 0, 0)
bpy.ops.object.text_add(location=(0, 0, 0))
dollar = bpy.context.active_object
dollar.data.body = "$"
dollar.data.align_x = "CENTER"
dollar.data.align_y = "CENTER"
dollar.data.size = 1.3
dollar.data.extrude = 0.04
dollar.data.bevel_depth = 0.012
dollar.parent = front
dollar.location = (0, 0, 0.13)
studio.assign(dollar, gold)

studio.shadow_catcher(scene)
studio.studio(scene)
studio.camera(scene, target=(0, 0, 0.75), distance=14, tilt=18, lens=100)
studio.render(scene)
