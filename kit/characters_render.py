"""blender --background --factory-startup --python characters_render.py -- <folder with jobs.json>
Draws each character (as made from, and as made) full length and face on.  Run by characters.py preview."""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

WORK = sys.argv[sys.argv.index('--') + 1]

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'BLENDER_WORKBENCH'
shading = scene.display.shading
shading.light = 'STUDIO'
shading.color_type = 'TEXTURE'
shading.show_backface_culling = False
scene.view_settings.view_transform = 'Standard'
scene.render.film_transparent = False
scene.world = bpy.data.worlds.new('w')
scene.world.color = (0.18, 0.18, 0.19)

cam = bpy.data.cameras.new('c')
cam.type = 'ORTHO'
camera = bpy.data.objects.new('c', cam)
scene.collection.objects.link(camera)
scene.camera = camera
materials = {}


def material(png):
    if png not in materials:
        m = bpy.data.materials.new(os.path.basename(png))
        m.use_nodes = True
        node = m.node_tree.nodes.new('ShaderNodeTexImage')
        node.image = bpy.data.images.load(png)
        m.node_tree.nodes.active = node
        materials[png] = m
    return materials[png]


def build(model):
    """Game space is y up, z forward, left handed: Blender's z up with the face towards -y."""
    me = bpy.data.meshes.new('m')
    me.from_pydata([(p[0], -p[2], p[1]) for p in model['v']], [], model['faces'])
    layer = me.uv_layers.new()
    k = 0
    for f in model['faces']:
        for i in f:
            u, v = model['uv'][i]
            layer.data[k].uv = (u, 1 - v)
            k += 1
    me.materials.append(material(model['png']))
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new('o', me)
    scene.collection.objects.link(ob)
    return ob


def shot(path, centre, height, width, size, turn):
    a = math.radians(turn)
    camera.location = centre + Vector((math.sin(a) * 10, -math.cos(a) * 10, 0))
    camera.rotation_euler = (math.radians(90), 0, a)
    cam.ortho_scale = max(height, width)
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


with open(os.path.join(WORK, 'jobs.json')) as f:
    jobs = json.load(f)
for job in jobs:
    for k, parts in enumerate(job['models']):
        objects = [build(m) for m in parts]
        pts = [Vector(v.co) for o in objects for v in o.data.vertices]
        lo = Vector([min(p[i] for p in pts) for i in range(3)])
        hi = Vector([max(p[i] for p in pts) for i in range(3)])
        tall = hi.z - lo.z
        centre = (lo + hi) / 2
        stem = os.path.join(WORK, '%s_%d_' % (job['name'], k))
        # the bind pose holds the arms out: frame the trunk and let the hands run to the edges
        shot(stem + 'body.png', centre, tall * 1.06, tall * 0.5, (380, 800), 18)
        head = Vector((centre.x, centre.y, hi.z - tall * 0.095))
        shot(stem + 'face.png', head, tall * 0.21, tall * 0.18, (520, 600), 22)
        for o in objects:
            bpy.data.meshes.remove(o.data)
