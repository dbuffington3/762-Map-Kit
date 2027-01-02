"""Preview sheets of the wealth tiers (kit/tiers.py): a piece of a real map as each tier builds it, and the things
of the well-kept quarter side by side.  Renders offline; nothing is installed or compiled.

python kit/tier_preview.py <game dir> <work dir> <out dir> <items | map:x:z:radius:label, x = z = auto: the busiest spot> ... [--blender <exe>]

<map> is a layout in layouts/.  Each gives <out dir>/tiers_<label>.png (from above) and tiers_<label>_eye.png.
The geometry is built here (it needs PIL) and drawn by Blender in the background (which has none): this file runs
in both.  The work dir receives textures decoded from your copy of the game: keep it out of any repository.
"""
import json
import math
import os
import pickle
import random
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'scripts')]
BLENDER = r'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe'


# ================================================================================================ with PIL: build
def plain(piece, offset=(0.0, 0.0), radius=None):
    """A piece's triangles as lists, only those within `radius` of `offset` if a radius is given."""
    out = {}
    for key, mesh in piece.meshes.items():
        if key[2] == 'unseen':
            continue
        for face in mesh.faces:
            pts = [mesh.verts[i] for i in face]
            if radius and any(min(v[k] for v in pts) > at + radius or max(v[k] for v in pts) < at - radius
                              for k, at in ((0, offset[0]), (2, offset[1]))):
                continue
            verts, uvs, faces = out.setdefault(key, ([], [], []))
            faces.append(list(range(len(verts), len(verts) + len(pts))))
            verts.extend((float(v[0] - offset[0]), float(v[1]), float(v[2] - offset[1])) for v in pts)
            uvs.extend((float(mesh.uvs[i][0]), float(mesh.uvs[i][1])) for i in face)
    return out


def built(name):
    import build
    import clutter
    import geom
    import tiers
    with open(os.path.join(HERE, '..', 'layouts', name + '.json'), encoding='utf-8') as f:
        layout = json.load(f)
    tiers.apply(layout)
    seed = layout.get('seed', 1)
    build.land.SKIRT = 6.0 if layout.get('backdrop') else 110.0
    ground = build.land.Terrain(layout.get('size', 96) / 2.0, seed, [tuple(h) for h in layout.get('hills', [])],
                                layout.get('peak', 46.0), layout.get('channels', []), layout.get('plateaus', []),
                                layout.get('relief', []), layout.get('roads', []), layout.get('rough', 1.0))
    if layout.get('sheer') or not ground.level():
        ground.use_drawn(1.0)
    placed = build.place_all(layout, ground, random.Random(seed))
    placed += clutter.add(layout, ground, placed)
    floor = geom.Piece()
    textures = dict(build.TEXTURES, **layout.get('textures', {}))
    for _, texture, mesh, far in build.land.ground_meshes(ground, textures):
        if not far:
            m = floor.mesh(texture, 1, 'road')
            base = len(m.verts)
            m.verts += mesh.verts
            m.uvs += mesh.uvs
            m.faces += [tuple(i + base for i in f) for f in mesh.faces]
    surfaces = [build.road_surface(ground, r, k) for k, r in enumerate(layout.get('roads', [])) if r.get('surface')]
    return ground, placed + surfaces + [floor]


def items():
    import clutter_models
    import urban_prefabs
    pieces, x = [], 0.0
    for function in clutter_models.AFFLUENT:
        pieces.append(function(random.Random(5)).place(x, 0.0, 0.0, 0.0))
        x += 2.7
    rng = random.Random(2)
    for k, (colour, top) in enumerate((('cream', 'coping'), ('cream', 'coping'), ('white', 'tile'), ('white', 'rail'))):
        pieces.append(urban_prefabs.compound_wall(rng, 4.0, 2.4, colour, 'fine', top).place(1.0 + k * 4.2, 0.0, -3.0, 0.0))
    for k, colour in enumerate(('terracotta', 'turquoise', 'ochre')):     # as it was: a new paint every two metres
        pieces.append(urban_prefabs.compound_wall(rng, 2.0, 2.4, colour, 'worn', 'glass').place(19.0 + k * 2.0, 0.0, -3.0, 0.0))
    return pieces


def main():
    import images
    import textures as own
    import vfs
    args = sys.argv[1:]
    blender = BLENDER
    if '--blender' in args:
        at = args.index('--blender')
        blender = args[at + 1]
        del args[at:at + 2]
    game_dir, work, out, jobs = args[0], os.path.abspath(args[1]), os.path.abspath(args[2]), args[3:]
    os.makedirs(os.path.join(work, 'textures'), exist_ok=True)
    game = vfs.Game(game_dir, mods=None)
    shots = []
    for job in jobs:
        if job == 'items':
            shots.append({'label': 'items', 'meshes': [plain(p) for p in items()]})
            continue
        name, x, z, radius, label = job.split(':')
        radius = float(radius)
        ground, pieces = built(name)
        if x == 'auto':                                 # where the most of the things put about are
            things = [p.bounds()[0] for p in pieces if getattr(p, 'clutter', False) and p.solids]
            x, z = max(((c[0], c[2]) for c in things), key=lambda c: sum(
                abs(o[0] - c[0]) < radius * 0.8 and abs(o[2] - c[1]) < radius * 0.8 for o in things))
            print('%s: looking at %.0f, %.0f' % (label, x, z))
        x, z = float(x), float(z)
        shots.append({'label': label, 'radius': radius, 'floor': float(ground.height(x, z)),
                      'meshes': [plain(p, (x, z), radius) for p in pieces]})
    pictures = {}
    for texture in {key[0] for shot in shots for m in shot['meshes'] for key in m}:
        path = os.path.join(work, 'textures', texture.replace('@', '-') + '.png')
        if texture in own.MAKERS:
            data = own.MAKERS[texture]()
        else:
            found = next((p for p in ('media/%s.dds' % texture, 'media/%s.tga' % texture) if game.has(p)), None)
            data = game.read(found) if found else None
        if data is None:
            print('MISSING TEXTURE', texture)
            continue
        with open(path, 'wb') as f:
            f.write(images.png(images.load(data)))
        pictures[texture] = path
    scene = os.path.join(work, 'tiers.pickle')
    with open(scene, 'wb') as f:
        pickle.dump((shots, pictures), f)
    subprocess.run([blender, '--background', '--factory-startup', '--python', os.path.abspath(__file__), '--',
                    scene, out], check=True)


# ============================================================================================ in Blender: draw
def draw():
    import bpy
    from mathutils import Vector
    scene_file, out = sys.argv[sys.argv.index('--') + 1:]
    with open(scene_file, 'rb') as f:
        shots, pictures = pickle.load(f)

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
        if texture in pictures:
            node = nodes.new('ShaderNodeTexImage')
            node.image = bpy.data.images.load(pictures[texture], check_existing=True)
            links.new(node.outputs['Color'], bsdf.inputs['Base Color'])
            if cut_out:
                links.new(node.outputs['Alpha'], bsdf.inputs['Alpha'])
        return mat

    def add(meshes):
        for (texture, level, kind), (verts, uvs, faces) in meshes.items():
            if kind == 'inner':
                continue
            data = bpy.data.meshes.new(texture)
            # a hair along each face's own normal: two-sided sheets are two faces in one place
            moved = [Vector(v) for v in verts]
            for f in faces:
                a, b, c = (Vector(verts[i]) for i in f[:3])
                n = (b - a).cross(c - a).normalized()
                for i in f:
                    moved[i] = Vector(verts[i]) + n * 0.002
            data.from_pydata([(v[0], v[2], v[1]) for v in moved], [], faces)    # game y is up, Blender z
            layer = data.uv_layers.new()
            for poly in data.polygons:
                for loop in poly.loop_indices:
                    u, v = uvs[data.loops[loop].vertex_index]
                    layer.data[loop].uv = (u, 1.0 - v)
            data.materials.append(material(texture, kind in ('leaf', 'decal', 'blend')))
            bpy.context.collection.objects.link(bpy.data.objects.new(texture, data))

    def stage(width, height):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
        sun.data.energy, sun.data.angle = 3.4, 0.02
        sun.rotation_euler = (math.radians(46), math.radians(26), 0)
        scene.collection.objects.link(sun)
        world = scene.world = bpy.data.worlds.new('w')
        world.use_nodes = True
        back = world.node_tree.nodes['Background']
        back.inputs['Color'].default_value = (0.55, 0.64, 0.8, 1)
        back.inputs['Strength'].default_value = 0.85
        camera = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
        scene.collection.objects.link(camera)
        scene.camera = camera
        scene.render.engine = 'CYCLES'
        scene.cycles.samples = 24
        scene.cycles.transparent_max_bounces = 64
        scene.view_settings.view_transform = 'Standard'
        scene.render.resolution_x, scene.render.resolution_y = width, height
        return scene

    def look(scene, path, towards, centre, span=None, at=None):
        """From above and in parallel (span across), or in perspective from the point `at`."""
        camera = scene.camera
        camera.data.clip_end = 1000
        if span:
            camera.data.type, camera.data.ortho_scale = 'ORTHO', span
            camera.location = centre + towards * 250
        else:
            camera.data.type, camera.data.lens = 'PERSP', 24
            camera.location = at
            towards = at - centre
        camera.rotation_euler = (-towards).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)

    def towards(turn, pitch):
        t, p = math.radians(turn), math.radians(pitch)
        return Vector((math.sin(t) * math.cos(p), math.cos(t) * math.cos(p), math.sin(p)))

    for shot in shots:
        label = shot['label']
        if label == 'items':
            scene = stage(1800, 600)
            bpy.ops.mesh.primitive_plane_add(size=600, location=(0, 0, -0.01))
            mat = bpy.data.materials.new('paving')
            mat.use_nodes = True
            mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.3, 0.27, 0.23, 1)
            bpy.context.object.data.materials.append(mat)
            for m in shot['meshes']:
                add(m)
            look(scene, os.path.join(out, 'tiers_items.png'), towards(10, 24), Vector((12.0, -1.0, 0.8)), 27.0)
            continue
        floor, radius = shot['floor'], shot['radius']
        for view in ('high', 'eye'):
            scene = stage(1400, 1000)
            for m in shot['meshes']:
                add(m)
            centre = Vector((0.0, 0.0, floor))
            if view == 'high':
                look(scene, os.path.join(out, 'tiers_%s.png' % label), towards(25, 46), centre, radius * 2.3)
            else:
                look(scene, os.path.join(out, 'tiers_%s_eye.png' % label), None, Vector(shot['aim']) if shot.get('aim') else centre + Vector((0, 0, 1.0)),
                     at=Vector(shot.get('eye') or (radius * 0.15, radius * 0.75, floor + 3.2)))
        print('rendered', label, flush=True)


if 'bpy' in sys.modules:
    draw()
elif __name__ == '__main__':
    main()
