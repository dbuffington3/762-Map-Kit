"""blender -b -P extract.py -- in.glb out.npz tex.png [faces]"""
import bpy, sys, numpy as np, bmesh
a = sys.argv[sys.argv.index('--') + 1:]
src, out, tex = a[:3]
want = int(a[3]) if len(a) > 3 else 0
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
o = [o for o in bpy.context.scene.objects if o.type == 'MESH']
assert len(o) == 1
o = o[0]
o.data.transform(o.matrix_world)
bpy.context.view_layer.objects.active = o
o.select_set(True)
bm = bmesh.new(); bm.from_mesh(o.data)
bmesh.ops.triangulate(bm, faces=bm.faces[:])
bm.to_mesh(o.data); bm.free()
n = len(o.data.polygons)
if want and n > want:
    m = o.modifiers.new('d', 'DECIMATE'); m.ratio = want / n
    bpy.ops.object.modifier_apply(modifier='d')
me = o.data
V = np.array([v.co for v in me.vertices], float)
me.calc_loop_triangles()
F = np.array([t.vertices for t in me.loop_triangles], int)
uv = me.uv_layers.active.data
T = np.array([[uv[l].uv for l in t.loops] for t in me.loop_triangles], float)
np.savez(out, V=V, F=F, T=T)
imgs = [n for m in me.materials for n in m.node_tree.nodes if n.type == 'TEX_IMAGE']
base = None
for m in me.materials:
    p = next(x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED')
    base = p.inputs['Base Color'].links[0].from_node.image
import os; base.filepath_raw = os.path.abspath(tex); base.file_format = 'PNG'; base.save()
print('OUT', len(V), len(F), base.size[:])
