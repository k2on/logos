"""Shared Blender setup for the illustrated icons: a clean scene, a
front-facing camera with a long lens, studio lights from the top left (the
icons' light), a shadow catcher for contact shadows, and a transparent
render. Scenes keyframe their moving parts over frames 1-72 (a 3 s loop at
24 fps) and name the frame that is the icon.

    blender --background --python icons/3d/<name>.py -- OUT.png            # the icon, 1024px
    blender --background --python icons/3d/<name>.py -- OUT_DIR --animate  # the loop, 512px frames"""

import math
import os
import sys

import bpy
from mathutils import Matrix, Vector


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    # This Blender build has no denoiser: enough samples instead.
    scene.cycles.samples = int(os.environ.get("SAMPLES", 384))
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_denoising = False
    scene.render.resolution_x = scene.render.resolution_y = 1024
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX" if "AgX" in [i.name for i in bpy.types.ColorManagedViewSettings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
    scene.view_settings.look = "None"
    world = bpy.data.worlds.new("world")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.8, 0.85, 0.95, 1)
    bg.inputs[1].default_value = 0.35
    return scene


def camera(scene, target=(0, 0, 0), distance=12.0, tilt=12.0, lens=105, ortho=None, azimuth=0.0):
    """A camera looking at `target`, raised by `tilt` degrees and turned
    `azimuth` degrees around it (45 with a tilt of about 30 is the
    isometric, block-in-a-game view)."""
    cam = bpy.data.cameras.new("cam")
    if ortho:
        cam.type = "ORTHO"
        cam.ortho_scale = ortho
    else:
        cam.lens = lens
    obj = bpy.data.objects.new("cam", cam)
    scene.collection.objects.link(obj)
    t = math.radians(tilt)
    az = math.radians(azimuth)
    flat = distance * math.cos(t)
    obj.location = (target[0] + flat * math.sin(az), target[1] - flat * math.cos(az), target[2] + distance * math.sin(t))
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = obj
    return obj


def area_light(scene, name, location, energy, size, colour=(1, 1, 1), target=(0, 0, 0)):
    light = bpy.data.lights.new(name, "AREA")
    light.energy = energy
    light.size = size
    light.color = colour
    obj = bpy.data.objects.new(name, light)
    scene.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    return obj


def studio(scene, key=900, fill=180, rim=500, azimuth=0.0):
    """Key light top-left-front, soft fill from the right, rim from behind,
    all turned with the camera so the light stays top-left in the picture."""
    rot = Matrix.Rotation(math.radians(azimuth), 3, "Z")
    area_light(scene, "key", rot @ Vector((-6, -7, 8)), key, 6, (1.0, 0.97, 0.92))
    area_light(scene, "fill", rot @ Vector((7, -6, 2)), fill, 8, (0.9, 0.95, 1.0))
    area_light(scene, "rim", rot @ Vector((2, 7, 6)), rim, 4)


def shadow_catcher(scene, z=0.0, size=40):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z))
    plane = bpy.context.active_object
    plane.is_shadow_catcher = True
    return plane


def material(name, colour, metallic=0.0, roughness=0.4, coat=0.0, transmission=0.0, emission=None, strength=1.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    p = mat.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*srgb_to_linear(colour), 1)
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in p.inputs:
        p.inputs["Coat Weight"].default_value = coat
    if transmission:
        p.inputs["Transmission Weight" if "Transmission Weight" in p.inputs else "Transmission"].default_value = transmission
    if emission:
        p.inputs["Emission Color" if "Emission Color" in p.inputs else "Emission"].default_value = (*srgb_to_linear(emission), 1)
        p.inputs["Emission Strength"].default_value = strength
    return mat


def wood(name, light, dark, scale=6.0, roughness=0.4, coat=0.5):
    """A procedural wood: wavy bands between two browns, distorted by noise."""
    mat = material(name, light, roughness=roughness, coat=coat)
    nt = mat.node_tree
    p = nt.nodes["Principled BSDF"]
    coord = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.inputs["Scale"].default_value = scale
    wave.inputs["Distortion"].default_value = 2.5
    wave.inputs["Detail"].default_value = 2.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*srgb_to_linear(dark), 1)
    ramp.color_ramp.elements[1].color = (*srgb_to_linear(light), 1)
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (0.3, 1.0, 1.6)  # long grain along x
    nt.links.new(coord.outputs["Object"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    return mat


def grain(mat, scale=180.0, strength=0.25):
    """A fine bump (leather, paper) on a material."""
    nt = mat.node_tree
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    return mat


def srgb_to_linear(hex_colour):
    h = hex_colour.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i : i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def assign(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def smooth(obj, bevel=None, segments=4):
    """Smooth shading, and optionally a rounded bevel on every edge."""
    if bevel:
        mod = obj.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = segments
        mod.limit_method = "NONE"
    for poly in obj.data.polygons:
        poly.use_smooth = True
    if hasattr(obj.data, "use_auto_smooth"):
        obj.data.use_auto_smooth = True
        obj.data.auto_smooth_angle = math.radians(40)


FRAMES = 72


def args():
    return sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []


def linear(obj, path, frame_values, index=-1):
    """Keyframe obj.<path> at (frame, value) pairs, with linear interpolation."""
    for frame, value in frame_values:
        if index >= 0:
            getattr(obj, path)[index] = value
        else:
            setattr(obj, path, value)
        obj.keyframe_insert(path, index=index, frame=frame)
    for fc in obj.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def eased(obj, path, frame_values, index=-1):
    """Keyframes with Blender's default smooth easing."""
    for frame, value in frame_values:
        if index >= 0:
            getattr(obj, path)[index] = value
        else:
            setattr(obj, path, value)
        obj.keyframe_insert(path, index=index, frame=frame)


def render(scene, icon_frame=1):
    a = args()
    scene.frame_start, scene.frame_end = 1, FRAMES
    scene.render.fps = 24
    if "--animate" in a:
        scene.render.resolution_x = scene.render.resolution_y = 512
        scene.cycles.samples = 128
        scene.render.filepath = a[0].rstrip("/") + "/frame-"
        bpy.ops.render.render(animation=True)
    else:
        scene.frame_set(icon_frame)
        if os.environ.get("DRAFT"):  # quick looks at shape: small and noisy
            scene.render.resolution_x = scene.render.resolution_y = 512
            scene.cycles.samples = 16
        scene.render.filepath = a[0]
        bpy.ops.render.render(write_still=True)
