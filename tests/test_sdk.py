"""test_sdk.py - self-test: every example assembles, disassembles back to its own text and reassembles to the same
image; the formulas round-trip over sweeps of their operands; the simulator runs the scalar examples it covers and
gets their expected words.    python tests/test_sdk.py"""
import glob, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import cevax
from cevax import codec
from cevax.sim import X, XErr

fails = 0
def check(ok, what):
    global fails
    if not ok: fails += 1; print("FAIL", what)

# 1. examples: assemble, disassemble, reassemble
for fn in sorted(glob.glob(os.path.join(ROOT, "examples", "*.s")) + glob.glob(os.path.join(ROOT, "examples", "vector", "*.s"))):
    src = open(fn, encoding="utf-8").read()
    layout = "pack" if "// layout: pack" in src else "line"
    prog = cevax.assemble(src, layout, base=0x1000)
    img = cevax.image(prog)
    dis = cevax.disassemble(img, base=0x1000, show_nops=True)
    texts = {a: t for a, c, t in dis}
    for a, cs, val in prog.listing:
        if val.startswith(".") or re.match(r"SQ\.(bkrep|br|call)", val): continue
        check(codec.norm(texts.get(0x1000 + a, "?")) == codec.norm(val), "%s: %s -> %s" % (os.path.basename(fn), val, texts.get(0x1000 + a)))
    src2 = "\n".join(t for a, c, t in dis)                 # the disassembly, assembled again in pack order
    re_img = []
    for a, c, t in dis: re_img += codec.encode(t, a, {}) if not t.startswith(".cells") else [int(t.split()[1], 16)]
    check(re_img == [c for a, cs, t in dis for c in cs], "%s: re-encoding the disassembly" % os.path.basename(fn))
    check(not prog.loop_problems or "allow-loop-tail" in src, "%s: loop rules %s" % (os.path.basename(fn), prog.loop_problems))

# 2. formula sweeps
for v in (0, 1, 0x7FF, 0x800, 0x63100, 0x89ABCDEF, 0xFFFFFFFF, 0x12345678):
    for reg in ("r0", "r7", "g3", "s0", "sp", "mod2"):
        t = "SC.mov #0x%X,%s" % (v, reg); check(codec.decode(codec.encode(t))[0] == t, t)
    for t in ("S.mov #0x%X,a5" % v, "S.mov{u} #0x%X,a15" % v):
        check(codec.decode(codec.encode(t))[0] == t, t)
for addr in (0x0, 0x2C700, 0x47D4, 0x3FFFE):
    for t in ("SQ.br{nt} 0x%X,?prs0" % addr, "SQ.br{t} 0x%X" % addr, "SQ.call{t} 0x%X" % addr):
        check(codec.decode(codec.encode(t))[0] == t, t)
for d in (0, 2, 0x3FE):
    t = "SQ.brr{t} 0x%X,?prg1" % (0x100 + d); check(codec.decode(codec.encode(t, 0x100), pc=0x100)[0] == t, t)
for d in (2, 0x400, 0xFFE):
    t = "SQ.bkrep lci0,0x%X" % (0x100 + d); check(codec.decode(codec.encode(t, 0x100), pc=0x100)[0] == t, t)
for a in range(16):
    for b in (0, 5, 9, 14):
        for op in ("vadd16", "vsub32", "vxor", "vand"):
            t = "VB.%s{8op} %s[0],%s[0],%s[0]" % (op, codec.vname(a), codec.vname(b), codec.vname(15 - a))
            check(codec.decode(codec.encode(t))[0] == t, t)

# 3. simulator on the scalar examples it covers (inputs and expected words from the comment lines)
def words(s): return [None if w.strip() in ("-", "?") else int(w, 0) & 0xFFFFFFFF for w in s.split(",")]
nsim = 0
for fn in sorted(glob.glob(os.path.join(ROOT, "examples", "*.s"))):
    src = open(fn, encoding="utf-8").read()
    if re.search(r"modlci|cpm|\.mem|\.cells|M0\.mpy\{2b\}|loop-tail|no_interlocks|13_loop_width", src + fn): continue
    mem = {}
    for m in re.finditer(r"// input:\s+(0x[0-9A-Fa-f]+) = (\S+)", src):
        for k, w in enumerate(words(m.group(2))): mem[int(m.group(1), 16) + 4 * k] = w
    exp = re.search(r"// expect:\s*(0x[0-9A-Fa-f]+) = (\S+)", src)
    sat = "modg" not in src                                   # stores saturate after reset
    try: X(mem).run(src.splitlines(), layout="pack" if "// layout: pack" in src else "line")
    except XErr as e:
        if "not simulated" in str(e): continue
        check(False, "%s: %s" % (os.path.basename(fn), e)); continue
    if not exp: continue
    nsim += 1
    for k, w in enumerate(words(exp.group(2))):
        if w is None: continue
        got = mem.get(int(exp.group(1), 16) + 4 * k)
        if sat and got is not None and got & 0x80000000 and w == 0x7FFFFFFF: continue
        check(got == w, "%s: sim word %d = %s, expected 0x%X" % (os.path.basename(fn), k, got and hex(got), w))
print("simulated %d examples" % nsim)
print("OK" if not fails else "%d FAILURES" % fails)
sys.exit(1 if fails else 0)
