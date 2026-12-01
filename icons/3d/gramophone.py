"""Announcements (harken): a gramophone with a flower (morning-glory) horn,
its record turning and its tone arm settling into the groove."""

import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(__file__))
import studio  # noqa: E402

scene = studio.reset()
walnut = studio.wood("walnut", "#7E4622", "#55290F", scale=3.0, coat=0.2, roughness=0.5)
brass = studio.material("brass", "#E8B64E", metallic=1.0, roughness=0.2)
brass_in = studio.material("brass-inside", "#E7A93C", metallic=1.0, roughness=0.32)
vinyl = studio.material("vinyl", "#060607", roughness=0.55, coat=0.1)
label = studio.material("label", "#E0453A", roughness=0.5)
felt = studio.material("felt", "#3A1F17", roughness=0.9)
# Where the horn and tone arm meet the cabinet: the left of the picture,
# toward the back (camera at azimuth 45).
ARM_BASE = ((-0.8 - 0.6) * math.sqrt(0.5), (-0.8 + 0.6) * math.sqrt(0.5), 0.98)


def ring_points(spine, radii, segments, petals=0, flare=0.0):
    """Vertex positions of a tube along `spine` with a radius per point.
    With `petals`, the cross-section turns into a flower toward the end:
    `petals` lobes, deepening to `flare` at the rim."""
    pts = []
    n = len(spine)
    u = None
    prev_t = None
    for i, (p, r) in enumerate(zip(spine, radii)):
        p = Vector(p)
        a = Vector(spine[max(i - 1, 0)])
        b = Vector(spine[min(i + 1, n - 1)])
        t = (b - a).normalized()
        # A rotation-minimizing frame: carry the ring's orientation along
        # the curve, so the petals don't twist where the horn turns.
        if u is None:
            up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
            u = t.cross(up).normalized()
        else:
            u = (prev_t.rotation_difference(t) @ u).normalized()
        prev_t = t
        v = t.cross(u).normalized()
        depth = flare * (i / (n - 1)) ** 3 if petals else 0.0
        for k in range(segments):
            ang = 2 * math.pi * k / segments
            lobe = abs(math.cos(petals * ang / 2)) ** 0.6 if petals else 1.0  # round petals, pinched seams
            pts.append(p + (u * math.cos(ang) + v * math.sin(ang)) * r * (1 - depth + depth * lobe))
    return pts


def tube(spine, radii, segments=64, name="tube", petals=0, flare=0.0):
    pts = ring_points(spine, radii, segments, petals, flare)
    bm = bmesh.new()
    verts = [bm.verts.new(p) for p in pts]
    for i in range(len(spine) - 1):
        for k in range(segments):
            a, b = i * segments + k, i * segments + (k + 1) % segments
            bm.faces.new((verts[a], verts[b], verts[b + segments], verts[a + segments]))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    mod = obj.modifiers.new("solid", "SOLIDIFY")
    mod.thickness = 0.03
    sub = obj.modifiers.new("smooth", "SUBSURF")
    sub.levels = 1
    sub.render_levels = 2
    for poly in mesh.polygons:
        poly.use_smooth = True
    return obj


# The cabinet: a walnut box with a brass band near its top.
# TABLE_H makes the cabinet taller (more table); everything on it rides up.
TABLE_H = float(os.environ.get("TABLE_H", 1))
LIFT = 0.9 * (TABLE_H - 1)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.45 * TABLE_H))
box = bpy.context.active_object
box.scale = (2.4, 2.4, 0.9 * TABLE_H)
studio.smooth(box, bevel=0.07)
studio.assign(box, walnut)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.76 + LIFT))
trim = bpy.context.active_object
trim.scale = (2.44, 2.44, 0.06)
studio.smooth(trim, bevel=0.02)
studio.assign(trim, brass)
for x in (-1.05, 1.05):  # little brass feet
    for y in (-1.05, 1.05):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.12, location=(x, y, 0.02))
        studio.assign(bpy.context.active_object, brass)

# The platter and record, turning.
bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=0.98, depth=0.06, location=(0.18, -0.18, 0.93))
platter = bpy.context.active_object
studio.smooth(platter, bevel=0.01, segments=2)
studio.assign(platter, felt)
bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=0.94, depth=0.025, location=(0, 0, 0.045))
record = bpy.context.active_object
studio.assign(record, vinyl)
record.parent = platter
for r in (0.45, 0.55, 0.65, 0.75, 0.85):  # grooves catch the light as rings
    bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=0.004, location=(0, 0, 0.058))
    g = bpy.context.active_object
    studio.assign(g, studio.material("groove", "#1C1C20", roughness=0.25))
    g.parent = platter
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.3, depth=0.03, location=(0, 0, 0.05))
lab = bpy.context.active_object
studio.assign(lab, label)
lab.parent = platter
bpy.ops.mesh.primitive_cube_add(size=1, location=(0.12, 0, 0.066))
mark = bpy.context.active_object  # a mark on the label shows the turning
mark.scale = (0.12, 0.03, 0.005)
studio.assign(mark, studio.material("label-mark", "#FFE3B0", roughness=0.5))
mark.parent = platter
studio.linear(platter, "rotation_euler", [(1, 0.0), (studio.FRAMES + 1, -2 * math.pi)], index=2)

# The tone arm: a brass tube from the horn's base, its head on the record.
pivot = bpy.data.objects.new("arm-pivot", None)
scene.collection.objects.link(pivot)
pivot.location = ARM_BASE
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.15, depth=0.2, location=ARM_BASE)
studio.assign(bpy.context.active_object, brass)
reach = (0.18 - ARM_BASE[0], -0.18 - ARM_BASE[1])
length = math.hypot(*reach) - 0.45
d = (reach[0] / math.hypot(*reach), reach[1] / math.hypot(*reach))
arm = tube([(0, 0, 0.08), (d[0] * length * 0.4, d[1] * length * 0.4, 0.14), (d[0] * length * 0.8, d[1] * length * 0.8, 0.12),
            (d[0] * length, d[1] * length, 0.04)], [0.05, 0.05, 0.045, 0.04], segments=24, name="arm")
studio.assign(arm, brass)
arm.parent = pivot
bpy.ops.mesh.primitive_cube_add(size=1, location=(d[0] * length, d[1] * length, 0.0))
head = bpy.context.active_object
head.scale = (0.16, 0.1, 0.08)
head.rotation_euler = (0, 0, math.atan2(d[1], d[0]))
studio.smooth(head, bevel=0.02)
studio.assign(head, brass)
head.parent = pivot
studio.eased(pivot, "rotation_euler", [(1, math.radians(8)), (18, math.radians(-2)), (40, math.radians(0)), (72, math.radians(8))], index=2)

# The horn, posed like an award statuette's but mirrored: out of the tone
# arm's base on the left, its neck rising and curving over, the bell opening
# up and to the right, a little toward the viewer. Points are given in the
# picture's terms (right, toward the viewer, up) for the 45-degree camera.
def bez(p0, p1, p2, p3, t):
    u = 1 - t
    return tuple(u ** 3 * a + 3 * u * u * t * b + 3 * u * t * t * c + t ** 3 * d for a, b, c, d in zip(p0, p1, p2, p3))


def picture(x, toward, z):
    """World coordinates from right / toward-the-viewer / up, as seen at azimuth 45."""
    s = math.sqrt(0.5)
    return ((x + toward) * s, (x - toward) * s, z)


BASE = picture(-0.8, -0.6, 1.0)
# Leaning right: the bell sits up and to the right of the cabinet, so the
# icon can be a diagonal, the flower bleeding off the top right and the
# cabinet off the bottom left.
# HORN_DROP lowers the bell (for trying positions); 0 is the chosen pose.
DROP = float(os.environ.get("HORN_DROP", 0))
LEAN = float(os.environ.get("HORN_LEAN", 0))  # the bell further right (+) or left (-)
TILT_UP = float(os.environ.get("HORN_TILT", 0))  # turns the bell's opening toward the sky
P = [BASE, picture(-1.15, -0.5, 2.1 - DROP * 0.4), picture(-0.3 + LEAN * 0.5, -0.05, 3.0 - DROP * 0.8),
     picture(0.7 + LEAN - 0.55 * TILT_UP, 0.55 - 0.35 * TILT_UP, 3.95 - DROP + 0.6 * TILT_UP)]
spine = [bez(*P, i / 59) for i in range(60)]


def horn_radii(open_amount):
    """Bell radius along the horn: wide open (1) or a closed bud (0)."""
    end = (0.6 + 1.32 * open_amount) * float(os.environ.get("BELL", 1))
    return [0.075 + end * (i / 59) ** (3.6 - 0.8 * open_amount) for i in range(60)]


# A morning-glory horn: eight petals, wide open; shape keys let it bloom.
horn = tube(spine, horn_radii(1.0), segments=160, name="horn", petals=8, flare=0.3)
# Brass outside, a deeper, warmer brass inside, so the mouth reads. (The
# tube's faces point inward, so Solidify's added shell is the inside.)
studio.assign(horn, brass)
horn.data.materials.append(brass_in)
solid = horn.modifiers["solid"]
solid.offset = 1.0
solid.material_offset = 1
horn.shape_key_add(name="open")
bud = horn.shape_key_add(name="bud", from_mix=False)
for i, p in enumerate(ring_points(spine, horn_radii(0.0), 160, petals=8, flare=0.12)):
    bud.data[i].co = p
# The splash: from a bud it blooms open, holds, and closes again.
for frame, value in [(1, 1.0), (8, 1.0), (30, 0.0), (52, 0.0), (72, 1.0)]:
    bud.value = value
    bud.keyframe_insert("value", frame=frame)

# Lift what sits on the cabinet (record, arm, horn) onto its taller top.
cabinet = {box.name, trim.name} | {o.name for o in scene.objects if o.type == "MESH" and o.name.startswith("Sphere")}
for o in list(scene.objects):
    if o.parent is None and o.name not in cabinet and o.type in {"MESH", "EMPTY"}:
        o.location.z += LIFT

# STYLE=apple: Apple's icon look rather than a photograph. Clean colours,
# gently shaded, no reflections, grain or grooves; Icon Composer's glass is
# what makes them shine.
if os.environ.get("STYLE") == "apple":
    def flat(name, colour, rough=0.75):
        return studio.material(name, colour, roughness=rough)
    palette = {
        "brass": flat("a-gold", "#F6BC3C"), "horn": flat("a-gold", "#F6BC3C"),
        "brass-inside": flat("a-gold-in", "#E98A1F"), "walnut": flat("a-walnut", "#9A5530"),
        "vinyl": flat("a-vinyl", "#24252C", 0.5), "label": flat("a-label", "#FF4D3D"),
        "label-mark": flat("a-mark", "#FFE6B8"), "felt": flat("a-felt", "#3B2C27"),
    }
    for o in scene.objects:
        if o.type != "MESH":
            continue
        if o.data.materials and o.data.materials[0] and o.data.materials[0].name == "groove":
            o.hide_render = True
            continue
        for i, m in enumerate(o.data.materials):
            if m and m.name in palette:
                o.data.materials[i] = palette[m.name]
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = 1.1

# PART renders one piece alone, for Icon Composer layers that each get their
# own Liquid Glass: "horn", or "table" (cabinet, record and arm).
part = os.environ.get("PART")
if part:
    for o in scene.objects:
        is_horn = o.name == "horn" or (o.parent is not None and o.parent.name == "horn")
        if o.type == "MESH":
            o.hide_render = is_horn != (part == "horn")

studio.shadow_catcher(scene)
studio.studio(scene, azimuth=float(os.environ.get("AZIMUTH", 45)))
# FRAMING=bleed frames tight for the diagonal, edge-to-edge icon; the
# default shows the whole object (for fitting, and the animation).
if os.environ.get("FRAMING") == "bleed":
    # TABLE_UP raises the cabinet in the picture (for trying positions).
    up = float(os.environ.get("TABLE_UP", 0))
    az = float(os.environ.get("AZIMUTH", 45))
    studio.camera(scene, target=picture(float(os.environ.get("PAN", 0)), 0.0, 1.95 - up + LIFT * 0.5), distance=16,
                  tilt=float(os.environ.get("TILT", 30)), ortho=float(os.environ.get("ORTHO", 3.6)), azimuth=az)
else:
    studio.camera(scene, target=(0.4, 0.2, 2.4), distance=16, tilt=30, ortho=7.8, azimuth=45)
studio.render(scene, icon_frame=40)
