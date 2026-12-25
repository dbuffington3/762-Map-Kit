"""Pack compiler output as <Name>.azp + <Name>_geom.mesh + <Name>_phys.mesh. args: out dir, name, borrow from .azp"""
import os, re, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import azp

out, name, donor = sys.argv[1:4]
marks = sys.argv[4] if len(sys.argv) > 4 else None      # shipped .azp to take MARKS.CP from (local tests only)
src = os.path.join(out, '..', 'src')
files = {}
for d, _, names in os.walk(out):
    for f in names:
        rel = os.path.relpath(os.path.join(d, f), out)
        if not rel.lower().endswith('meshbase.dat'):
            files[rel.upper()] = open(os.path.join(d, f), 'rb').read()
# The compiler never tests a SELF_ILLUMINATION mesh for transparency (leaves then draw with solid white
# edges), so mark the records that list transparent textures ourselves.
for line in open(os.path.join(src, 'index.s3p'), encoding='cp1251'):
    found = re.search(r'"([^"]*)" coord=', line)
    if found and ' Transparent ' in line:
        old = ('\n%s Transparent 0\r' % found.group(1)).encode('cp1251')
        files['TRANSPARENCYINFO'] = files['TRANSPARENCYINFO'].replace(old, old.replace(b' 0\r', b' 1\r'))
for rel in ('PhysicsGeom\\index.s3p', 'Torch.ini', 'Spots\\Spots.dir'):
    files[rel.upper()] = open(os.path.join(src, rel), 'rb').read()
d = azp.Azp(donor)                      # settings the compiler does not write
for e in d.entries:
    if e[0].upper() in ('DIM', 'SOUNDMUSIC'):
        files[e[0].upper()] = d.read(e)
for rel in ('Minimap.tga', 'Minimap.ini'):
    if os.path.exists(os.path.join(src, rel)):
        files[rel.upper()] = open(os.path.join(src, rel), 'rb').read()
for f in os.listdir(src):                  # ground-blend descriptions, which the compiler ignores
    if f.upper().endswith('.GROUND'):
        files[f.upper()] = open(os.path.join(src, f), 'rb').read()
if marks:
    files['MARKS.CP'] = azp.Azp(marks).read('MARKS.CP')
azp.write(name + '.azp', sorted(files.items()))
shutil.copyfile(os.path.join(out, 'MeshBase.dat'), name + '_geom.mesh')
shutil.copyfile(os.path.join(out, 'PhysicsGeom', 'MeshBase.dat'), name + '_phys.mesh')
print('packed', len(files), 'files:', ', '.join(sorted(files)))
