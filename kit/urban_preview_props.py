"""Preview sheets for the props (urban_props*.py): each from a high camera and from eye level, with faces turned away
left out as the game leaves them out, so a missing side shows as a hole.

blender --background --factory-startup --python kit/urban_preview_props.py -- <game dir> <out dir> [--only a,b]

Pictures go to <out dir>/<name>_high.jpg and <name>_eye.jpg.  Textures of the game are decoded into
<out dir>/game-textures: keep that out of any repository.
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# the camera, lights and textures of urban_preview.py (its own sheet is not run)
_source = open(os.path.join(HERE, 'urban_preview.py'), encoding='utf-8').read()
_args = sys.argv[sys.argv.index('--') + 1:]
_only = None
if '--only' in _args:
    _at = _args.index('--only')
    _only = _args[_at + 1].split(',')
    del _args[_at:_at + 2]
exec(compile(_source.split('# ------------------------------------------------------------------------------------------- textures')[0],
             'urban_preview', 'exec'))

import urban_props


def one_sided(mat):
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    if 'culled' in nodes:
        return
    out_node = nodes['Material Output']
    shader = out_node.inputs['Surface'].links[0].from_socket
    mix, clear, geo = nodes.new('ShaderNodeMixShader'), nodes.new('ShaderNodeBsdfTransparent'), nodes.new('ShaderNodeNewGeometry')
    mix.name = 'culled'
    links.new(geo.outputs['Backfacing'], mix.inputs['Fac'])
    links.new(shader, mix.inputs[1])
    links.new(clear.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out_node.inputs['Surface'])


def add_culled(piece):
    for (texture, level, kind), mesh in piece.meshes.items():
        if kind == 'inner' or not mesh.faces:
            continue
        data = bpy.data.meshes.new(texture)
        # y and z swap places (Blender is z up), which mirrors the piece: turn each face round to keep its front
        # sheets seen from both sides are two faces in one place, which Cycles draws black: a hair apart
        verts = [np.array(v, float) for v in mesh.verts]
        moved = list(verts)
        for f in mesh.faces:
            n = np.cross(verts[f[1]] - verts[f[0]], verts[f[2]] - verts[f[0]])
            n /= np.linalg.norm(n) or 1.0
            for i in f:
                moved[i] = verts[i] + 0.002 * n
        data.from_pydata([(v[0], v[2], v[1]) for v in moved], [], [list(f)[::-1] for f in mesh.faces])
        layer = data.uv_layers.new()
        for face in data.polygons:
            for loop in face.loop_indices:
                u, v = mesh.uvs[data.loops[loop].vertex_index]
                layer.data[loop].uv = (u, 1.0 - v)
        mat = material(texture, kind in ('leaf', 'decal', 'blend'))
        one_sided(mat)
        data.materials.append(mat)
        bpy.context.collection.objects.link(bpy.data.objects.new(texture, data))


for name, function in urban_props.PROPS.items():
    if _only and name not in _only:
        continue
    piece = function(random.Random(3))
    for view, turn_, pitch in (('high', 30, 52), ('eye', 24, 6)):
        scene = stage(640, 480, 16)
        scene.cycles.transparent_max_bounces = 64
        add_culled(piece)
        shoot(scene, os.path.join(out, '%s_%s.jpg' % (name, view)), turn_, pitch)
    print('rendered', name, flush=True)
