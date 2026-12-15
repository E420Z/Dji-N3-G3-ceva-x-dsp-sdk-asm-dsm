"""layout.py - from source text to a program image, and from an image back to instructions.

Program memory is a sequence of 16-byte lines (8 cells). The core runs each line from its HIGHEST-address cell down
(the line-reversal rule): logical (execution) byte address a and memory byte address map onto each other with
lmap(a) = (a & ~0xF) | (0xE - (a & 0xF)).

Layouts:
  line  one instruction per line, run last in its line (in the line's low memory cells), NOPs before it (simple,
        always safe)
  pack  instructions back to back in execution order, never straddling a line; '.align' starts a new line

Source syntax: one instruction per line ('//' comments; '#' starts an immediate), 'label:' lines, and
  nop, halt, .align, .cells C C ..  (cells in execution order), .mem C C ..  (cells in memory order).
"""
import re
from .codec import encode, decode, NOP, EncodeError

def lmap(a):
    return (a & ~0xF) | (0xE - (a & 0xF))

def parse_src(src):
    items = []
    for raw in src.splitlines():
        raw = re.sub(r"(//|;;).*$", "", raw)
        for part in raw.split(";"):
            s = part.strip()
            if not s: continue
            m = re.match(r"^([A-Za-z_]\w*):$", s)
            items.append(("label", m.group(1)) if m else ("ins", s))
    return items

def _cells_of(text, pc, labels):
    tl = text.lower()
    if tl.startswith(".cells"): return [int(x, 16) for x in text.split()[1:]]
    if tl.startswith(".mem"): return [int(x, 16) for x in text.split()[1:]][::-1]
    return encode(text, pc, labels)

class Program:
    """assemble(src) -> Program: .mem {memory byte offset: cell}, .size (bytes), .labels {name: logical offset},
    .listing [(logical offset, cells, text)], .loop_problems [str]"""
    def __init__(self): self.mem = {}; self.size = 0; self.labels = {}; self.listing = []; self.loop_problems = []

def assemble(src, layout="pack", base=0, pad=0):
    """base: the program-memory byte address of offset 0 (absolute branch and call targets are base + offset)"""
    items = parse_src(src)
    sizes = []; dummy = {v: base + 0x10 for k, v in items if k == "label"}
    for kind, val in items:
        if kind != "ins": continue
        if val.lower() == ".align": sizes.append(0); continue
        try: sizes.append(len(_cells_of(val, base + 0x10000, dummy)))
        except EncodeError: sizes.append(2)
    addrs = []; line = 0; pos = 0; si = 0; labels = {}; pending = []
    for kind, val in items:
        if kind == "label": pending.append(val); continue
        if val.lower() == ".align":
            if pos: line += 16; pos = 0
            si += 1; continue
        n = sizes[si]; si += 1
        if layout == "line":
            a = line + 2 * (8 - n); line += 16                 # the line's last packet: its low memory cells
        else:
            if pos + n > 8: line += 16; pos = 0
            a = line + 2 * pos; pos += n + pad
            if pos >= 8: line += 16; pos = 0
        for p in pending: labels[p] = a
        pending = []; addrs.append(a)
    end = line + (16 if pos else 0)
    for p in pending: labels[p] = end
    prog = Program(); prog.labels = labels; absl = {k: base + v for k, v in labels.items()}
    si = ai = 0; log = {}
    for kind, val in items:
        if kind != "ins": continue
        si += 1
        if val.lower() == ".align": continue
        a = addrs[ai]; ai += 1
        cs = _cells_of(val, base + a, absl)
        if len(cs) != sizes[si - 1]: raise EncodeError("size changed between passes: %s" % val)
        for k, c in enumerate(cs): log[a + 2 * k] = c
        prog.listing.append((a, cs, val))
    for o in range(0, end, 2): prog.mem[o] = NOP
    for a, c in log.items(): prog.mem[lmap(a)] = c
    prog.size = end
    prog.loop_problems = loop_rules(prog.listing, labels)
    return prog

def loop_rules(listing, labels):
    """device rules for SQ.bkrep: the two packets after a loop's last instruction run on every pass (put two nop there),
    and a body of one instruction does not loop."""
    out = []; starts = {a: (val, cs) for a, cs, val in listing}
    for i, (a, cs, val) in enumerate(listing):
        m = re.match(r"SQ\.bkrep\s+lci\d+\s*,\s*([A-Za-z_]\w*)$", val.strip())
        if not m or labels.get(m.group(1)) not in starts: continue
        name, end = m.group(1), labels[m.group(1)]
        if i + 1 < len(listing) and listing[i + 1][0] == end: out.append("loop %s: a one-instruction body does not loop" % name)
        p = end + 2 * len(starts[end][1])
        for k in range(2):
            if p in starts:
                v2, c2 = starts[p]
                if v2.strip().lower() != "nop":
                    out.append("loop %s: '%s' runs on every pass (the two packets after the loop end): put two nop there" % (name, v2.strip()))
                p += 2 * len(c2)
            else: p += 2
    return out

def image(prog):
    """memory-order cells from offset 0"""
    return [prog.mem.get(o, NOP) for o in range(0, prog.size, 2)]

def disassemble(cells, base=0, show_nops=False):
    """memory-order cells (first cell at byte address base, base 16-byte aligned) -> [(address, cells, text)]
    (address = the instruction's logical (execution-order) byte address: the one branches and loops use)"""
    cells = list(cells) + [NOP] * (-len(cells) % 8)
    out = []
    for L in range(0, len(cells), 8):
        logical = cells[L:L + 8][::-1]                       # execution order within the line
        i = 0
        while i < 8:
            pc = base + 2 * (L + i)
            text, n = decode(logical, i, pc)
            if text != "nop" or show_nops:
                out.append((pc, logical[i:i + n], text))
            i += n
    return out
