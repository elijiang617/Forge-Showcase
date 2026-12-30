"""Builds the staircase in Blender. Run it through 'make.py', or:

    blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python build.py -- --out out

It works only in the collection "Stairs" and replaces what an earlier run put there.
"""

import argparse
import dataclasses
import json
import math
import pathlib
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import stairs

NAME = "Stairs"
MARK = "made_by_stairs"


def remove(thing):
    """An object and its mesh, camera or light, if nothing else uses it."""
    data = thing.data
    bpy.data.objects.remove(thing)
    if data and not data.users:
        bpy.data.batch_remove([data])


def clear():
    """Removes only what this program made, with its meshes, so that a second run adds nothing twice."""
    group = bpy.data.collections.get(NAME)
    if not group:
        group = bpy.data.collections.new(NAME)
        bpy.context.scene.collection.children.link(group)
    for thing in [o for o in group.objects if o.get(MARK)]:
        remove(thing)
    return group


def material(name, color, rough, metal=0.0, grain=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    nodes.clear()
    out, skin = nodes.new("ShaderNodeOutputMaterial"), nodes.new("ShaderNodeBsdfPrincipled")
    skin.inputs["Roughness"].default_value, skin.inputs["Metallic"].default_value = rough, metal
    links.new(skin.outputs[0], out.inputs[0])
    if grain:  # long, narrow noise reads as wood
        place, scale, noise, ramp = (nodes.new("ShaderNode" + n) for n in ("TexCoord", "Mapping", "TexNoise", "ValToRGB"))
        scale.inputs["Scale"].default_value = (1.2, 22, 22)
        noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 2.5, 6
        dark = tuple(c * (1 - grain) for c in color)
        ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (*dark, 1), (*color, 1)
        ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.35, 0.68
        for a, b in ((place.outputs["Object"], scale.inputs[0]), (scale.outputs[0], noise.inputs[0]), (noise.outputs[0], ramp.inputs[0]), (ramp.outputs[0], skin.inputs["Base Color"])):
            links.new(a, b)
    else:
        skin.inputs["Base Color"].default_value = (*color, 1)
    return m


def add(group, name, data, at=(0, 0, 0)):
    thing = bpy.data.objects.new(name, data)
    thing.location, thing[MARK] = at, True
    group.objects.link(thing)
    return thing


def mesh(group, name, shape, skin):
    points, faces = shape
    data = bpy.data.meshes.new(name)
    data.from_pydata(points, [], faces)
    if data.validate():
        raise RuntimeError(f"Blender had to repair the shape {name}")
    data.materials.append(skin)
    return add(group, name, data)


def look(thing, target):
    thing.rotation_euler = (Vector(target) - thing.location).to_track_quat("-Z", "Y").to_euler()


def build(s, l):
    group = clear()
    stone = material("Stairs stone", l.body, 0.85)
    wood = material("Stairs oak", l.treads, l.rough, grain=l.grain)
    floor = material("Stairs floor", l.floor, 0.9)
    mesh(group, "Body", stairs.body(s), stone)
    for i, shape in enumerate(stairs.treads(s), 1):
        edge = mesh(group, f"Tread {i:02}", shape, wood).modifiers.new("Soft edge", "BEVEL")
        edge.width, edge.segments = 0.006, 3
    size = max(s.length, s.height, s.width)
    ground = size * 12
    mesh(group, "Floor", ([(-ground, -ground, 0), (ground, -ground, 0), (ground, ground, 0), (-ground, ground, 0)], [(0, 1, 2, 3)]), floor)
    middle = (0, s.length * 0.5, s.height * 0.44)
    for name, at, power, wide in (("Key light", (-1.1, -0.9, 1.7), 42, 0.8), ("Fill light", (1.5, -0.6, 0.9), 12, 1.4), ("Back light", (0.5, 2.0, 1.8), 22, 0.6)):
        lamp = bpy.data.lights.new(name, "AREA")
        lamp.energy, lamp.size = power * size * size * l.light, wide * size
        look(add(group, name, lamp, tuple(m + a * size for m, a in zip(middle, (*stairs.around(at[0], at[1], l.light_turn), at[2])))), middle)
    lens = bpy.data.cameras.new("Camera")
    lens.lens = l.lens
    camera = add(group, "Camera", lens)
    bpy.context.scene.camera = camera
    world = bpy.data.worlds.get("Stairs sky") or bpy.data.worlds.new("Stairs sky")
    world.use_nodes = True
    sky = world.node_tree.nodes.get("Background")
    if sky:
        sky.inputs[0].default_value, sky.inputs[1].default_value = (0.62, 0.69, 0.78, 1), l.sky
    bpy.context.scene.world = world
    return camera, middle, size


def view(camera, middle, size, side, l):
    x, y, z = {"front": (-1.35, -1.55, 0.95), "side": (2.35, -0.25, 0.35)}[side]
    camera.location = tuple(m + a * size * l.distance for m, a in zip(middle, (*stairs.around(x, y, l.turn), z)))
    camera.location.z = max(camera.location.z, 0.3)
    look(camera, middle)
    camera.data.clip_end = size * 60 * max(1, l.distance)


def measure():
    """What is really in the scene, read back from Blender."""
    group = bpy.data.collections[NAME]
    solid = [o for o in group.objects if o.name.startswith(("Body", "Tread"))]
    bpy.context.view_layer.update()
    corners = [o.matrix_world @ v.co for o in solid for v in o.data.vertices]
    span = [(min(c[i] for c in corners), max(c[i] for c in corners)) for i in range(3)]
    skin = lambda name: next(n for n in bpy.data.materials[name].node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs
    ramp = next((n.color_ramp.elements[1].color for n in bpy.data.materials["Stairs oak"].node_tree.nodes if n.type == "VALTORGB"), skin("Stairs oak")["Base Color"].default_value)
    looks = {"treads": [round(c, 5) for c in ramp[:3]], "body": [round(c, 5) for c in skin("Stairs stone")["Base Color"].default_value[:3]], "rough": round(skin("Stairs oak")["Roughness"].default_value, 5), "lens": bpy.context.scene.camera.data.lens,
             "camera": [round(v, 4) for v in bpy.context.scene.camera.location], "lamps": {o.name: [round(o.data.energy, 3), [round(v, 4) for v in o.location]] for o in group.objects if o.type == "LIGHT"}, "sky": round(bpy.context.scene.world.node_tree.nodes["Background"].inputs[1].default_value, 5)}
    return {"looks": looks, "objects": len(group.objects), "treads": sum(o.name.startswith("Tread") for o in solid), "meshes": len(bpy.data.meshes), "materials": sorted(m.name for m in bpy.data.materials if m.name.startswith(NAME)),
            "lights": sum(o.type == "LIGHT" for o in group.objects), "cameras": sum(o.type == "CAMERA" for o in group.objects),
            "low": [round(a, 5) for a, _ in span], "high": [round(b, 5) for _, b in span], "tops": sorted(round(max((o.matrix_world @ v.co).z for v in o.data.vertices), 5) for o in solid if o.name.startswith("Tread"))}


def main(args):
    p = argparse.ArgumentParser(prog="build.py")
    p.add_argument("--out", required=True)
    for name, kind in (("steps", int), ("rise", float), ("tread", float), ("width", float)):
        p.add_argument("--" + name, type=kind)
    p.add_argument("--height", type=float, help="whole height. Chooses steps and rise")
    p.add_argument("--samples", type=int, default=48)
    p.add_argument("--size", type=int, default=960)
    p.add_argument("--no-render", action="store_true")
    for name, what in (("treads", "treads"), ("body", "stone"), ("floor", "floor")):
        p.add_argument(f"--{name}-color", type=stairs.color, dest=name, help=f"{what}: a color such as #c08040")
    for name, (usual, low, high, what) in stairs.LOOK.items():
        p.add_argument("--" + name.replace("_", "-"), type=float, help=f"{what}. {low:g} to {high:g}, usually {usual:g}")
    a = p.parse_args(args)
    l = stairs.Look(**{f.name: getattr(a, f.name) for f in dataclasses.fields(stairs.Look) if getattr(a, f.name) is not None})
    given = {n: getattr(a, n) for n in ("steps", "rise", "tread", "width") if getattr(a, n) is not None}
    if a.height is not None:
        if {"steps", "rise"} & set(given):
            raise stairs.Fault("Give either --height, or --steps and --rise.")
        s = stairs.Stairs.climb(a.height, **given)
    else:
        s = stairs.Stairs(**given)
    out = pathlib.Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    for thing in [o for o in bpy.data.objects if o.name in ("Cube", "Light", "Camera") and not o.get(MARK)] if not bpy.data.filepath else []:
        remove(thing)  # only Blender's own starting objects, and only in a new file
    camera, middle, size = build(s, l)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device, scene.cycles.samples, scene.cycles.use_denoising = "CPU", a.samples, True
    scene.render.resolution_x, scene.render.resolution_y = a.size, round(a.size * 0.75)
    scene.view_settings.view_transform = "AgX"
    made = {}
    for side in ("side", "front"):
        view(camera, middle, size, side, l)
        if not a.no_render:
            print(f"STAIRS rendering {side}", flush=True)
            scene.render.filepath = str(out / f"{side}.png")
            bpy.ops.render.render(write_still=True)
            made[side] = f"{side}.png"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "stairs.blend"))
    facts = {"asked": vars(s) | {"height": s.height, "length": s.length}, "look": vars(l), "advice": s.advice, "found": measure(), "pictures": made, "blender": bpy.app.version_string}
    (out / "facts.json").write_text(json.dumps(facts, indent=1), "utf-8")
    print("STAIRS done", flush=True)


if __name__ == "__main__":
    try:
        main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    except stairs.Fault as fault:
        print("STAIRS fault:", fault)
        sys.exit(3)
