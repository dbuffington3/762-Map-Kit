"""LHA -lh7- (static Huffman + LZSS) decoder, the packing of Brigade E5's .e5p entries."""

def decode(data, size):
    out = bytearray()
    buf, have, at = 0, 0, 0

    def peek(n):
        nonlocal buf, have, at
        while have < n:
            buf = (buf << 8) | (data[at] if at < len(data) else 0)
            at += 1
            have += 8
        return (buf >> (have - n)) & ((1 << n) - 1)

    def drop(n):
        nonlocal have, buf
        peek(n)
        have -= n
        buf &= (1 << have) - 1

    def bits(n):
        v = peek(n)
        drop(n)
        return v

    def table(lengths):                      # canonical Huffman: code of 16-bit prefix -> symbol
        look, code, top = {}, 0, max(lengths)
        lut = [0] * (1 << top)
        for n in range(1, top + 1):
            for s, ln in enumerate(lengths):
                if ln == n:
                    lut[code << (top - n):(code + 1) << (top - n)] = [s] * (1 << (top - n))
                    code += 1
            code <<= 1
        return lut, top, lengths

    def one(sym):
        return [sym], 0, None

    def take(t):
        lut, top, lengths = t
        if not top:
            return lut[0]
        s = lut[peek(top)]
        drop(lengths[s])
        return s

    def small(nn, nbit, special):
        n = bits(nbit)
        if not n:
            return one(bits(nbit))
        lengths, i = [0] * nn, 0
        while i < min(n, nn):
            c = bits(3)
            if c == 7:
                while bits(1):
                    c += 1
            lengths[i] = c
            i += 1
            if i == special:
                i += bits(2)
        return table(lengths)

    def chars(pt):
        n = bits(9)
        if not n:
            return one(bits(9))
        lengths, i = [0] * 510, 0
        while i < min(n, 510):
            c = take(pt)
            if c <= 2:
                i += 1 if c == 0 else bits(4) + 3 if c == 1 else bits(9) + 20
            else:
                lengths[i] = c - 2
                i += 1
        return table(lengths)

    left = 0
    while len(out) < size:
        if not left:
            left = bits(16)
            c_table = chars(small(19, 5, 3))
            p_table = small(17, 5, -1)
        left -= 1
        c = take(c_table)
        if c < 256:
            out.append(c)
            continue
        length = c - 253
        p = take(p_table)
        if p:
            p = (1 << (p - 1)) + bits(p - 1)
        start = len(out) - p - 1
        for k in range(length):
            out.append(out[start + k] if start + k >= 0 else 0x20)
    return bytes(out[:size])
