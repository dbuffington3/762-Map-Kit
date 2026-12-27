"""Read Brigade E5's archives: <name>.e5i (index, scrambled like 7.62's .azp) and <name>.e5p (data).

Index: u32 count, then per file: u8 name length, name, u32 offset, u32 stored, u32 size, u8, u8 method
(0 = as is, 1 = LHA -lh7-).  Sector settings in WorldINI\\SECTORS use the same scrambling.
"""
import struct

import azp
import lha


def unscramble(data):
    return azp.Cipher().run(data)


class Pack:
    def __init__(self, base):
        with open(base + '.e5i', 'rb') as f:
            index = unscramble(f.read())
        self.data = base + '.e5p'
        count, at = struct.unpack_from('<I', index)[0], 4
        self.entries = {}
        for _ in range(count):
            length = index[at]
            name = index[at + 1:at + 1 + length].decode('cp1251')
            at += 1 + length
            offset, stored, size, _, method = struct.unpack_from('<IIIBB', index, at)
            at += 14
            self.entries[name.upper()] = (offset, stored, size, method)

    def read(self, name):
        offset, stored, size, method = self.entries[name.upper()]
        with open(self.data, 'rb') as f:
            f.seek(offset)
            raw = f.read(stored or size)
        if method == 0:
            return raw[:size]
        if method == 1:
            return lha.decode(raw, size)
        raise ValueError('%s: packing method %d is not handled' % (name, method))
