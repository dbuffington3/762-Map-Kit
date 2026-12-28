"""Render a sheet of every asset in Blender, textured from the player's own copy of the game.

blender --background --factory-startup --python preview.py -- <game dir> <texture cache dir> <out.png>

The texture cache holds pictures decoded from the game; keep it out of any repository.
"""
import math
import os
import random
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'scripts')]
import assets
import images
import vfs

game_dir, cache, out = sys.argv[sys.argv.index('--') + 1:]
game = vfs.Game(game_dir, mods=None)


def material(texture, cut_out):
    name = texture + ('_cut' if cut_out else '')
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = nodes['Principled BSDF']
    bsdf.inputs['Roughness'].default_value = 0.95
    bsdf.inputs['Specular IOR Level'].default_value = 0.1
    path = next((p for p in ('media/%s.dds' % texture, 'media/%s.tga' % texture) if game.has(p)), None)
    if path is None:
        print('MISSING TEXTURE', texture)
        return mat
    png = os.path.join(cache, texture + '.png')
    if not os.path.exists(png):
        with open(png, 'wb') as f:
            f.write(images.png(images.load(game.read(path))))
    node = nodes.new('ShaderNodeTexImage')
    node.image = bpy.data.images.load(png)
    links.new(node.outputs['Color'], bsdf.inputs['Base Color'])
    if cut_out:
        links.new(node.outputs['Alpha'], bsdf.inputs['Alpha'])
    return mat


def add(piece, label, at):
    for (texture, level, kind), mesh in piece.meshes.items():
        if kind == 'inner':
            continue
        # game space is left-handed with y up; Blender wants z up
        data = bpy.data.meshes.new(label)
        data.from_pydata([(v[0] + at[0], v[2] + at[1], v[1]) for v in mesh.verts], [], [f for f in mesh.faces])
        layer = data.uv_layers.new()
        for poly in data.polygons:
            for loop in poly.loop_indices:
                u, v = mesh.uvs[data.loops[loop].vertex_index]
                layer.data[loop].uv = (u, 1.0 - v)
        data.materials.append(material(texture, kind in ('leaf', 'decal', 'blend')))
        bpy.context.collection.objects.link(bpy.data.objects.new(label, data))


os.makedirs(cache, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
x = y = row = 0.0
cells = []
for group, functions in assets.CATALOGUE.items():
    for function in functions:
        piece = function(random.Random(3))
        lo, hi = piece.bounds()
        wide, deep = max(hi[0] - lo[0], 3.0), hi[2] - lo[2]
        if x + wide > 46:
            x, y, row = 0.0, y - row - 5.0, 0.0
        add(piece, function.__name__, (x - lo[0], y - hi[2]))
        cells.append((function.__name__, x + wide / 2, y - deep - 1.6))
        x += wide + 3.0
        row = max(row, deep)
ink = bpy.data.materials.new('ink')
ink.use_nodes = True
ink.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.01, 0.01, 0.01, 1)
for name, cx, cy in cells:
    text = bpy.data.curves.new(name, 'FONT')
    text.body, text.size, text.align_x = name, 1.0, 'CENTER'
    ob = bpy.data.objects.new(name, text)
    ob.location = (cx, cy, 0.05)
    ob.data.materials.append(ink)
    scene.collection.objects.link(ob)

bottom = y - row - 4
bpy.ops.mesh.primitive_plane_add(size=400, location=(23, bottom / 2, -0.02))
floor = bpy.data.materials.new('floor')
floor.use_nodes = True
floor.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.17, 0.13, 0.09, 1)
bpy.context.object.data.materials.append(floor)

sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
sun.data.energy, sun.data.angle = 3.2, 0.02
sun.rotation_euler = (math.radians(40), math.radians(30), 0)
scene.collection.objects.link(sun)
world = scene.world = bpy.data.worlds.new('w')
world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.55, 0.62, 0.75, 1)
world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.7

camera = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
scene.collection.objects.link(camera)
scene.camera = camera
camera.data.type = 'ORTHO'
pitch = math.radians(52)
target = Vector((23, bottom / 2, 0))
camera.rotation_euler = (math.pi / 2 - pitch, 0, 0)
camera.location = target + Vector((0, -math.cos(pitch), math.sin(pitch))) * 120
tall = -bottom * math.sin(pitch) + 8
camera.data.ortho_scale = max(50.0, tall)
scene.render.resolution_x = 1600
scene.render.resolution_y = int(1600 * min(2.2, max(0.6, tall / 50.0)))
if scene.render.resolution_y > scene.render.resolution_x:
    camera.data.ortho_scale = tall
    scene.render.resolution_y = 2400
    scene.render.resolution_x = int(2400 * 50.0 / tall)
scene.render.engine = 'CYCLES'
scene.cycles.samples = 48
scene.cycles.transparent_max_bounces = 32
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'
prefs.get_devices()
for device in prefs.devices:
    device.use = True
scene.cycles.device = 'GPU'
scene.view_settings.view_transform = 'Standard'
scene.render.filepath = out
bpy.ops.render.render(write_still=True)
print('rendered', len(cells), 'assets')
