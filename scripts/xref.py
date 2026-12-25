import struct, sys
d = open(sys.argv[1], 'rb').read()
pe = struct.unpack_from('<I', d, 0x3c)[0]; n = struct.unpack_from('<H', d, pe+6)[0]; o = struct.unpack_from('<H', d, pe+20)[0]; base = struct.unpack_from('<I', d, pe+52)[0]
S = [struct.unpack_from('<8sIIII', d, pe+24+o+40*i) for i in range(n)]
_, vs, rva, rs, ro = S[0]
for t in sys.argv[2:]:
    i = d.find(t.encode())
    s = next(x for x in S if x[4] <= i < x[4] + x[3]); va = base + s[2] + i - s[4]
    j = d.find(struct.pack('<I', va), ro)
    while 0 <= j < ro + rs:
        print('0x%x@X%d' % (base + rva + j - 1 - ro, j), end=' '); j = d.find(struct.pack('<I', va), j + 1)
