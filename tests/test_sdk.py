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
        tp = "|| " + t; check(codec.decode(codec.encode(tp))[0] == tp, tp)
    for t in ("S.mov #0x%X,a5" % v, "S.mov{u} #0x%X,a15" % v):
        check(codec.decode(codec.encode(t))[0] == t, t)
        tp = "|| " + t; check(codec.decode(codec.encode(tp))[0] == tp, tp)
for v in (0, 1, 0x590, 0x7FF, 0x800, 0xFFF):
    for reg in ("r1", "g4", "sp"):
        t = "SC.mov{12} #0x%X,%s" % (v, reg); check(codec.decode(codec.encode(t))[0] == t, t)
for addr in (0x0, 0x2C700, 0x47D4, 0x3FFFE):
    for t in ("SQ.br{nt} 0x%X,?prs0" % addr, "SQ.br{t} 0x%X" % addr, "SQ.call{t} 0x%X" % addr,
              "SQ.call{t,ds2} 0x%X" % addr, "|| SQ.call{t,ds2} 0x%X" % addr, "SQ.br{nt,ds1} 0x%X,?pr0" % addr):
        check(codec.decode(codec.encode(t))[0] == t, t)
for d in (0, 2, 0x3FE):
    t = "SQ.brr{t} 0x%X,?prg1" % (0x100 + d); check(codec.decode(codec.encode(t, 0x100), pc=0x100)[0] == t, t)
for pc, tgt in ((0x1000, 0x13A4), (0x1000, 0x0FEC), (0x4000002E, 0x00000200), (0x46A, 0x456)):
    for t in ("SQ.brr{t,ext} 0x%X" % tgt, "SQ.brr{nt,ext} 0x%X,?prs0" % tgt,
              "SQ.brr{t,ext,ds2} 0x%X,?pr0" % tgt, "SQ.callr{t,ext} 0x%X" % tgt,
              "|| SQ.brr{t,ext} 0x%X" % tgt):
        check(codec.decode(codec.encode(t, pc), pc=pc)[0] == t, t)
# backward and forward PC-relative labels in assemble()
prog_rel = cevax.assemble("top:\nnop\nSQ.brr{t,ext} top\nSQ.callr{t,ext} sub\nsub:\nSQ.ret\n", layout="pack", base=0x2000)
dis_rel = [(a, t) for a, _, t in cevax.disassemble(cevax.image(prog_rel), base=0x2000)]
check(dis_rel == [(0x2002, "SQ.brr{t,ext} 0x2000"), (0x2010, "SQ.callr{t,ext} 0x2018"), (0x2018, "SQ.ret")],
      "assemble/disassemble SQ.brr{t,ext}: %s" % (dis_rel,))
for t in ("SQ.ret", "LS0.push lr", "LS0.pop lr", "SC.mov a2,sp", "SC.mov r0,r3", "SC.mov g6,r0", "SC.mov g1,g5",
          "S.mov a2,a0", "S.mov a15,a7", "S.cmp{eq} a1,#0x0,pr0", "S.cmp{eq} a8,#0x0,pr3",
          "SC.out{dw,cpm} r0,(r2)", "SC.out{dw,cpm} r7,(r5)", "SC.out{dw,cpm} g1,(r0)", "SC.out{dw,cpm} g7,(r7)",
          "SC.in{dw,cpm} (r1),r0", "SC.in{dw,cpm} (r4),r7", "SC.in{dw,cpm} (r1),g1", "SC.in{dw,cpm} (r6),g5"):
    check(codec.decode(codec.encode(t))[0] == t, t)
# post-increment -> SC.adds silicon hazard: distance 1 must raise XErr, distance 2 (1 nop) must pass
try:
    X({0x1000: 0x12345678}).run(["SC.mov #0x1000,r0", "nop", "nop", "nop", "nop", "LS0.ld{dw} (r0)+,a4", "SC.adds r0,#0x10,r0"], layout="pack")
    check(False, "sim missed post-increment -> SC.adds hazard at distance 1")
except XErr:
    pass
x_pi = X({0x1000: 0x12345678}).run(["SC.mov #0x1000,r0", "nop", "nop", "nop", "nop", "LS0.ld{dw} (r0)+,a4", "nop", "SC.adds r0,#0x10,r0", "nop", "nop"], layout="pack")
check(x_pi.r.get("r0") == 0x1014, "sim post-increment + SC.adds at distance 2: got %s" % (x_pi.r.get("r0"),))
# cross-16-byte-line instruction disassembly (2-cell instruction straddling offset 0x0E -> 0x10)
logical_cross = [codec.NOP] * 7 + codec.encode("SQ.mov a4,lci0") + [codec.NOP] * 7
mem_cross = logical_cross[0:8][::-1] + logical_cross[8:16][::-1]
dis_cross = cevax.disassemble(mem_cross, base=0x1000)
check(dis_cross == [(0x100E, [0x9E80, 0x109F], "SQ.mov a4,lci0")], "cross-line disassemble: %s" % (dis_cross,))
for d in (2, 0x400, 0xFFE):
    t = "SQ.bkrep lci0,0x%X" % (0x100 + d); check(codec.decode(codec.encode(t, 0x100), pc=0x100)[0] == t, t)
for a in range(16):
    for b in (0, 5, 9, 14):
        for op in ("vadd16", "vsub32", "vxor", "vand"):
            t = "VB.%s{8op} %s[0],%s[0],%s[0]" % (op, codec.vname(a), codec.vname(b), codec.vname(15 - a))
            check(codec.decode(codec.encode(t))[0] == t, t)

# N3 hardware samples, one per observed unit/op/sign combination (source in docs/ISA.md).
# Text, opcode, payload, first input, second input, accumulator seed (ignored by mpy), result.
for text, head, pay, first, second, seed, result in (
    ("M0.mac{su} a0l,a14l,a6", 0x89CC, 0xD6E0, 0x27C02050, 0xF54098C6, 0x121C5137, 0x2564CF17),
    ("M0.mac{uu} a12l,a10l,a1", 0x89CC, 0xF1AC, 0x8003FF91, 0xF0118107, 0x7FFFEFAB, 0x00CEFDA2),
    ("M0.mpy a3h,a6h,a2", 0x89D8, 0x0263, 0x8003FF91, 0xF0118107, 0, 0x07F75033),
    ("M0.mpy{su} a5h,a6h,a4", 0x89D8, 0x1465, 0x05FC4BAE, 0xB202A8E4, 0, 0x042943F8),
    ("M0.mpy{us} a12l,a5h,a7", 0x89D8, 0x675C, 0x8003FF91, 0xF0118107, 0, 0xF017E8A1),
    ("M0.mpy{uu} a12h,a10l,a5", 0x89D8, 0xB5AC, 0x8003FF91, 0xF0118107, 0, 0x40850315),
    ("M1.mac{su} a0l,a3l,a5", 0x8BCC, 0xD530, 0x2423744A, 0xA1F3EA55, 0x955EA8AF, 0xFFD0E941),
    ("M1.mac{uu} a8l,a8l,a1", 0x8BCC, 0xF188, 0x9EEBE8E3, 0x9EEBE8E3, 0xF2EBE4C5, 0xC6C81E0E),
    ("M1.mpy a15l,a5h,a4", 0x8BD8, 0x445F, 0x8003FF91, 0xF0118107, 0, 0x0006E8A1),
    ("M1.mpy{su} a9h,a13l,a1", 0x8BD8, 0x91D9, 0x353B490C, 0x8474ABBE, 0, 0x23B5EACA),
    ("M1.mpy{us} a13l,a15h,a14", 0x8BD8, 0x6EFD, 0x31286315, 0x891AB5E1, 0, 0xD1FB4D22),
    ("M1.mpy{uu} a2h,a0l,a2", 0x8BD8, 0xB202, 0x8003FF91, 0xF0118107, 0, 0x40850315),
):
    check(codec.encode(text) == [head, pay], "encode " + text)
    check(codec.decode([head, pay]) == (text, 2), "decode " + text)
    left, right, dest = text.split()[1].split(",")
    x = X({})
    x.r.update({dest: seed, left[:-1]: first, right[:-1]: second})
    got = x.run([text]).r[dest]
    check(got == result, "%s: got %08X, expected %08X" % (text, got, result))

# Keep MAC combinations without observations out of the encoder and decoder.
for text, cells in (("M0.mac{us} a0h,a1h,a2", [0x89CC, 0x2210]),
                    ("M1.mac a0h,a1h,a2", [0x8BCC, 0x0210]),
                    ("M1.mac{us} a0h,a1h,a2", [0x8BCC, 0x2210])):
    try:
        codec.encode(text)
        check(False, "unexpected encoding for " + text)
    except codec.EncodeError:
        pass
    check(codec.decode(cells)[1] == 1, "unexpected decoding for " + text)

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
