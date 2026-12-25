"""Put the shanty town on the world map: its two sector files, and a copy of a save that knows about it.

usage: addsector.py <game dir> <source save> <new save name> <world map x> <world map y>

The sector files go in as loose files (no shipped archive is changed). The source save is not touched and an
existing save is never overwritten.  Removing Data/WorldINI/Sectors/Shanty.ini* and the new save undoes it all.
"""
import math, os, re, sys, tempfile, zlib
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
sys.path.insert(0, os.path.dirname(here))
import azp_read, azp_write, shanty

game, source, new_name = sys.argv[1:4]
x, y = float(sys.argv[4]), float(sys.argv[5])
target = os.path.join(game, 'Saves', new_name + '.285.azp')
if os.path.exists(target):
    sys.exit('%s already exists, choose another name' % target)

folder = os.path.join(game, 'Data', 'WorldINI', 'Sectors')
os.makedirs(folder, exist_ok=True)
ini = ('Sector\r\nName "Shanty Town"\r\nPack "mapkit_shanty"\r\n'
       'Desc "A crowded shanty town on three levels. Close quarters."\r\nPos %g %g\r\nVisible 1\r\n' % (x, y))
open(os.path.join(folder, 'Shanty.ini'), 'wb').write(ini.encode('cp1251'))

# named places: one near the middle of each side, on open ground outside the town
places, spots, edge = [], [], shanty.HALF + 4
for dx, dz in ((0, -1), (1, 0), (0, 1), (-1, 0)):
    px, pz = shanty.CX + dx * edge, shanty.CZ + dz * edge
    spots.append((px, shanty.GROUND + shanty.height(dx * edge, dz * edge), pz, None))
    places.append('Place  "entry"%g %g %g \r\nRadius  2 \r\nLookAt  %g %g %g \r\n' % (
        px, shanty.GROUND, pz, shanty.CX, shanty.GROUND, shanty.CZ))
# the squad arrives and leaves through exit places; the game crashes on arrival without any
for px, py, pz, _ in spots:
    places.append('ExitPlace  %g %g %g \r\nRadius  3 \r\n' % (px, py, pz))
# somewhere to park beside each entry: every shipped sector with exit places has car places too
for px, py, pz, _ in spots:
    along = (8, 0) if px == shanty.CX else (0, 8)
    places.append('CarPlace  %g %g %g \r\nRadius  3 \r\nLookAt  %g %g %g \r\n' % (
        px + along[0], py, pz + along[1], px + 2 * along[0], py, pz + 2 * along[1]))
open(os.path.join(folder, 'Shanty.ini.places'), 'wb').write((''.join(places) + 'END  ').encode('cp1251'))   # without END the game loops forever

with open(source, 'rb') as f:
    entries = {}
    for name, off, csz, usz in azp_read.toc(f):
        keep = f.tell()
        f.seek(off)
        entries[name] = zlib.decompress(f.read(csz))
        f.seek(keep)
text = entries['MAIN.SAV']
if b'Shanty.ini' in text:
    sys.exit('that save already has the town')

next_id = re.search(rb'NextSectorID  (\d+)', text)
count = re.search(rb'SectorsCount  (\d+)', text)
number = int(next_id.group(1))
records = re.findall(rb'ININame  "WorldINI\\+SECTORS\\+([^"]+)"\s+ID  \d+\s+Pos  (\S+) (\S+)', text, re.I)
close = sorted((math.dist((x, y), (float(a), float(b))), n.decode()) for n, a, b in records)[:3]
print('nearest on the world map:', ['%s %.0f' % (n, d) for d, n in close])

record = (b'ININame  "WorldINI\\SECTORS\\Shanty.ini"\nID  %d \nPos  %g %g \nRadius  8 \nVisible  1 \nVisited  0 \n'
          b'ForceHidden  0 \nLeavable  1 \nUnderGroundLocation  0 \nRandomLocation  0 \nOwner  0 \n'
          b'Reputation  0 \nTasks  0 \n') % (number, x, y)
at = text.index(b'ActiveSector', count.end())   # after the last sector
text = text[:at] + record + text[at:]
text = text.replace(count.group(0), b'SectorsCount  %d' % (int(count.group(1)) + 1), 1)
text = text.replace(next_id.group(0), b'NextSectorID  %d' % (number + 1), 1)

# the state of a sector nobody has visited: the shortest one in the save
blank = min((v for n, v in entries.items() if n.upper().startswith('SECTORS')), key=len)

with tempfile.TemporaryDirectory() as tmp:
    main, descr = os.path.join(tmp, 'main'), os.path.join(tmp, 'descr')
    open(main, 'wb').write(text)
    open(descr, 'wb').write(re.sub(rb'Save  "[^"]*"', b'Save  "MAPKIT TEST world map"', entries['DESCR.TXT']))
    # every sector needs a state file: without it the game frees the sector while loading it
    azp_write.build(source, target, {'MAIN.SAV': main, 'DESCR.TXT': descr}, {'SECTORS\\%d.SAV' % number: blank})
print('wrote', target, 'with sector', number)
