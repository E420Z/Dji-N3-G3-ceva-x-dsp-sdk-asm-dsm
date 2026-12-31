"""N3 scalar field layouts, in execution order. See docs/N3.md for evidence.

Field lists are least significant bit first. The suffixes distinguish encodings
that would otherwise share the same assembly, including short immediates.
"""


def bits(cell, start, width):
    return [(cell, start + bit) for bit in range(width)]


def form(pattern, fixed, signed=(), **fields):
    layout = {name: [(j, c, b, 0) for j, (c, b) in enumerate(positions)]
              for name, positions in fields.items()}
    variant = dict(n=len(fixed), fixed=fixed, fields=layout, signed=signed, cats={}, same={})
    return pattern.split()[0], pattern, [variant]


def scalar_forms():
    a, b, d = (bits(1, start, 4) for start in (0, 4, 8))
    for unit, head in enumerate((0x89E6, 0x8BE6)):
        for name, mode in (("add", 0xC000), ("sub", 0x8000)):
            yield form("M%d.%s{b15} {A},{B},{D}" % (unit, name), (head, mode), A=a, B=b, D=d)

    # SC uses the same five-bit register namespace as SC.mov.
    x, y, z = (bits(1, start, 5) for start in (0, 5, 10))
    for head, flags, name in ((0xB3C8, 0, "index{1}"), (0xB3C9, 0, "index{2}"),
                              (0xB3CB, 0, "index{4}"), (0xB3C8, 0x8000, "diff")):
        yield form("SC." + name + " {X:sc},{Y:sc},{Z:sc}", (head, flags), X=x, Y=y, Z=z)

    # SC displacement has a separate subtract bit, including negative zero.
    disp = bits(1, 10, 6) + bits(0, 0, 2)
    for name, flag in (("adds", 0), ("subs", 4)):
        for width, head, extra in ((8, 0xB390, ()), (18, 0xF390, (0x3800,))):
            yield form("SC.%s{%d} {X:sc},{I:i},{Y:sc}" % (name, width),
                       (head | flag, 0) + extra, X=x, Y=y, I=disp + bits(2, 0, width - 8))

    yield form("M0.add{18} {A},{I:i},{D}", (0xC9E9, 0, 0x3800),
               A=a, D=d, I=b + bits(1, 12, 4) + bits(2, 0, 10))

    for width, head, extra in ((11, 0x8DEC, ()), (21, 0xCDEC, (0x3800,))):
        value = bits(1, 0, 8) + bits(1, 14, 2) + bits(0, 0, 1) + bits(2, 0, width - 11)
        for suffix, flag, signed in (("", 0x1000, ("I",)), (",u", 0x3000, ())):
            yield form("S.mov{%d%s} {I:i},{D}" % (width, suffix),
                       (head, flag) + extra, signed, I=value, D=d)

    yield form("SC.mov{22} {I:i},{D:sc}", (0xF3B4, 0, 0x3800),
               I=bits(1, 5, 11) + bits(0, 0, 1) + bits(2, 0, 10), D=x)

    # Full prefix carries the top 24 bits. Restrict to observed add variants.
    high = bits(1, 0, 16) + bits(0, 0, 8)
    yield form("SC.adds{32} {X:sc},{I:i},{Y:sc}", (0xF800, 0, 0xB390, 0),
               X=bits(3, 0, 5), Y=bits(3, 5, 5), I=bits(3, 10, 6) + bits(2, 0, 2) + high)
    for unit, head in enumerate((0x89E9, 0x8BE9)):
        yield form("M%d.add{32} {A},{I:i},{D}" % unit, (0xF800, 0, head, 0),
                   A=bits(3, 0, 4), D=bits(3, 8, 4), I=bits(3, 4, 4) + bits(3, 12, 4) + high)
