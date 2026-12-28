"""The urban preview sheet: every texture, every prefab, a demo layout, and an index.html that works from disk.

blender --background --factory-startup --python kit/urban_preview.py -- <game dir> <out dir> [<demo layout.json>]
        [--only name,name]

Renders with Cycles on the processor (it leaves the graphics card to whatever else is running).  A few prefab
parts (tyres, leaves) use the game's own pictures, decoded from your copy into <out dir>/game-textures: keep that
folder out of any repository.
"""
import html
import json
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'scripts')]
import urban_prefabs
import urban_textures
import assets
import build
import images
import terrain
import vfs

args = sys.argv[sys.argv.index('--') + 1:]
only = None
if '--only' in args:
    at = args.index('--only')
    only = args[at + 1].split(',')
    del args[at:at + 2]
game_dir, out = args[0], os.path.abspath(args[1])
demo = args[2] if len(args) > 2 else None
game = vfs.Game(game_dir, mods=None)
for folder in ('textures', 'prefabs', 'game-textures'):
    os.makedirs(os.path.join(out, folder), exist_ok=True)


def file_of(texture):
    return texture.replace('@', '-') + '.png'


def texture_path(name):
    """A PNG of the texture, ours or (cached) the game's; None if there is none."""
    if name in urban_textures.MAKERS:
        path = os.path.join(out, 'textures', file_of(name))
        if not os.path.exists(path):
            with open(path, 'wb') as f:
                f.write(images.png(images.load(urban_textures.MAKERS[name]())))
        return path
    path = os.path.join(out, 'game-textures', file_of(name))
    if not os.path.exists(path):
        found = next((p for p in ('media/%s.dds' % name, 'media/%s.tga' % name) if game.has(p)), None)
        if found is None:
            return None
        with open(path, 'wb') as f:
            f.write(images.png(images.load(game.read(found))))
    return path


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
    path = texture_path(texture)
    if path is None:
        print('MISSING TEXTURE', texture)
        return mat
    node = nodes.new('ShaderNodeTexImage')
    node.image = bpy.data.images.load(path)
    links.new(node.outputs['Color'], bsdf.inputs['Base Color'])
    if cut_out:
        links.new(node.outputs['Alpha'], bsdf.inputs['Alpha'])
    return mat


def plain(name, rgb):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = tuple(rgb) + (1,)
    mat.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 1.0
    return mat


def add(piece, upto=2):
    """Put a piece in the scene; upto=1 leaves off roofs and upper floors."""
    for (texture, level, kind), mesh in piece.meshes.items():
        if kind == 'inner' or level > upto or not mesh.faces:
            continue
        data = bpy.data.meshes.new(texture)
        # a hair along each face's own normal: two-sided sheets are two faces in one place, which Blender's
        # renderer draws black (the game draws only the side that looks at it)
        verts = [np.array(v, float) for v in mesh.verts]
        moved = list(verts)
        for f in mesh.faces:
            n = np.cross(verts[f[1]] - verts[f[0]], verts[f[2]] - verts[f[0]])
            n /= np.linalg.norm(n) or 1.0
            for i in f:
                moved[i] = verts[i] + 0.002 * n
        # game space is left-handed with y up; Blender wants z up
        data.from_pydata([(v[0], v[2], v[1]) for v in moved], [], [list(f) for f in mesh.faces])
        layer = data.uv_layers.new()
        for poly in data.polygons:
            for loop in poly.loop_indices:
                u, v = mesh.uvs[data.loops[loop].vertex_index]
                layer.data[loop].uv = (u, 1.0 - v)
        data.materials.append(material(texture, kind in ('leaf', 'decal', 'blend')))
        bpy.context.collection.objects.link(bpy.data.objects.new(texture, data))


def stage(size_x, size_y, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=600, location=(0, 0, -0.03))
    bpy.context.object.data.materials.append(plain('earth', (0.19, 0.145, 0.095)))
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sun.data.energy, sun.data.angle = 3.4, 0.02
    sun.rotation_euler = (math.radians(46), math.radians(26), 0)          # from the south-east, on to the fronts
    scene.collection.objects.link(sun)
    world = scene.world = bpy.data.worlds.new('w')
    world.use_nodes = True
    back = world.node_tree.nodes['Background']
    back.inputs['Color'].default_value = (0.55, 0.64, 0.8, 1)
    back.inputs['Strength'].default_value = 0.85
    camera = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = 'ORTHO'
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.threads_mode = 'FIXED'
    scene.render.threads = max(2, (os.cpu_count() or 4) // 3)
    scene.view_settings.view_transform = 'Standard'
    scene.render.resolution_x, scene.render.resolution_y = size_x, size_y
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 88
    return scene


def shoot(scene, path, turn, pitch):
    """Frame everything but the ground; turn: degrees the onlooker stands east of the front (+z) side."""
    bpy.context.view_layer.update()
    points = [ob.matrix_world @ Vector(c) for ob in scene.collection.all_objects
              if ob.type == 'MESH' and ob.data.materials[0].name != 'earth' for c in ob.bound_box]
    t, p = math.radians(turn), math.radians(pitch)
    towards = Vector((math.sin(t) * math.cos(p), math.cos(t) * math.cos(p), math.sin(p)))  # to the camera
    camera = scene.camera
    camera.rotation_euler = (-towards).to_track_quat('-Z', 'Y').to_euler()
    matrix = camera.rotation_euler.to_matrix()
    right, up = matrix.col[0], matrix.col[1]
    xs, ys = [q.dot(right) for q in points], [q.dot(up) for q in points]
    depth = sum((q.dot(towards) for q in points), 0.0) / len(points)
    centre = right * ((max(xs) + min(xs)) / 2) + up * ((max(ys) + min(ys)) / 2) + towards * depth
    camera.location = centre + towards * 250
    camera.data.clip_end = 1000
    aspect = scene.render.resolution_x / scene.render.resolution_y
    camera.data.ortho_scale = 1.08 * max(max(xs) - min(xs), (max(ys) - min(ys)) * aspect, 3.0)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def signature(function):
    names = function.__code__.co_varnames[:function.__code__.co_argcount]
    defaults = function.__defaults__ or ()
    start = len(names) - len(defaults)
    return ', '.join('%s=%r' % (n, defaults[i - start]) if i >= start else n for i, n in enumerate(names) if i)


# ------------------------------------------------------------------------------------------- textures
for name in urban_textures.MAKERS:
    texture_path(name)
print('textures written:', len(urban_textures.MAKERS))

# ------------------------------------------------------------------------------------------- prefabs
shown = []
for group, functions in urban_prefabs.CATALOGUE.items():
    for function in functions:
        name = function.__name__
        views = ['%s.jpg' % name]
        if name in urban_prefabs.ENTERABLE:
            views.append('%s_inside.jpg' % name)
        shown.append((group, name, signature(function), (function.__doc__ or '').strip(), views))
        if only and name not in only:
            continue
        piece = function(random.Random(3))
        scene = stage(720, 540, 20)
        add(piece)
        shoot(scene, os.path.join(out, 'prefabs', views[0]), 32, 34)
        if len(views) > 1:
            scene = stage(720, 540, 16)
            add(piece, upto=1)
            shoot(scene, os.path.join(out, 'prefabs', views[1]), 18, 62)
        print('rendered', name, flush=True)

# ------------------------------------------------------------------------------------------- demo
demo_views = []
if demo:
    with open(demo, encoding='utf-8') as f:
        layout = json.load(f)
    ground = terrain.Terrain(layout['size'] / 2.0, layout.get('seed', 1), rough=layout.get('rough', 1.0))
    placed = build.place_all(layout, ground, random.Random(layout.get('seed', 1)))
    demo_views = [('demo_top.jpg', 'From above', 0, 89.9, 2), ('demo_south.jpg', 'From the south', -180, 38, 2),
                  ('demo_north.jpg', 'From the north', 25, 38, 2), ('demo_open.jpg', 'Roofs off', -165, 55, 1)]
    for file, _, turn, pitch, upto in demo_views:
        if only and 'demo' not in only:
            continue
        scene = stage(1600, 1300, 24)
        for piece in placed:
            add(piece, upto)
        shoot(scene, os.path.join(out, file), turn, pitch)
        print('rendered', file, flush=True)

# ------------------------------------------------------------------------------------------- index.html
esc = html.escape
page = ['<!DOCTYPE html><meta charset="utf-8"><title>Urban kit preview</title>',
        '<style>body{font:14px/1.45 system-ui,sans-serif;background:#1c1c1a;color:#ddd;margin:24px}'
        'h1,h2{font-weight:600}a{color:#e0b060}img{max-width:100%;display:block;border-radius:4px}'
        '.grid{display:grid;gap:14px;grid-template-columns:repeat(auto-fill,minmax(420px,1fr))}'
        '.tex{display:grid;gap:10px;grid-template-columns:repeat(auto-fill,minmax(150px,1fr))}'
        '.card{background:#272724;padding:10px;border-radius:6px}.pair{display:grid;gap:6px;'
        'grid-template-columns:1fr 1fr}code{color:#e0b060;word-break:break-all}figure{margin:0}'
        'figcaption{font-size:12px}</style>',
        '<h1>Urban kit preview</h1><p>Renders of the kit\'s geometry in Blender, not screenshots of the game. '
        'Click a picture to see it full size. <a href="#prefabs">Prefabs</a> &middot; '
        '<a href="#textures">Textures</a></p>']
if demo_views:
    page.append('<h2>Demo street block</h2><p>Layout: <a href="mk_urban_demo.json">mk_urban_demo.json</a></p>'
                '<div class="grid">')
    page += ['<div class="card"><a href="%s"><img src="%s" alt="%s"></a>%s</div>' % (f, f, t, t)
             for f, t, *_ in demo_views]
    page.append('</div>')
page.append('<h2 id="prefabs">Prefabs</h2>')
last = None
for group, name, params, doc, views in shown:
    if group != last:
        if last:
            page.append('</div>')
        page.append('<h3>%s</h3><div class="grid">' % esc(group))
        last = group
    pictures = ''.join('<a href="prefabs/%s"><img src="prefabs/%s" alt="%s"></a>' % (v, v, name) for v in views)
    page.append('<div class="card"><div class="%s">%s</div><b>%s</b>%s<br><code>%s</code><br>%s</div>' % (
        'pair' if len(views) > 1 else 'one', pictures, name,
        ' (enterable; right: roof off)' if len(views) > 1 else '', esc(params), esc(doc)))
page.append('</div><h2 id="textures">Textures</h2><div class="tex">')
for key, name in urban_textures.NAMES.items():
    page.append('<figure><a href="textures/%s"><img src="textures/%s" alt="%s"></a><figcaption><code>%s</code>'
                '</figcaption></figure>' % (file_of(name), file_of(name), key, key))
page.append('</div>')
with open(os.path.join(out, 'index.html'), 'w', encoding='utf-8') as f:
    f.write('\n'.join(page))
print('index.html written: %d prefabs, %d textures' % (len(shown), len(urban_textures.NAMES)))
