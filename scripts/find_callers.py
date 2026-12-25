import struct, sys
d = open(sys.argv[1], 'rb').read()
pe = struct.unpack_from('<I', d, 0x3c)[0]; n = struct.unpack_from('<H', d, pe+6)[0]; opt = struct.unpack_from('<H', d, pe+20)[0]
base = struct.unpack_from('<I', d, pe+52)[0]
name, vs, rva, rs, ro = [struct.unpack_from('<8sIIII', d, pe+24+opt+40*i) for i in range(n)][0]
text = d[ro:ro+rs]; want = {int(a, 16) for a in sys.argv[2:]}
i = text.find(b'\xe8')
while i >= 0 and i + 5 <= len(text):
    t = (base + rva + i + 5 + struct.unpack_from('<i', text, i+1)[0]) & 0xffffffff
    if t in want: print(hex(t), 'called from', hex(base + rva + i))
    i = text.find(b'\xe8', i+1)
