"""sim.py - a single-issue interpreter for scalar code and selected vector operations.

The N3 extensions in docs/N3.md reuse existing latency classes as estimates.

It runs assembler source text (the same syntax cevasm.py takes) with 32-bit semantics, follows labels, hardware loops
(SQ.bkrep) and absolute branches written with labels (SQ.br{nt} LABEL,?prs0 / SQ.br{t} LABEL), and checks every register
read against the issue distance measured on the device. The core has no interlocks: reading a result too early returns
the OLD value on the hardware; here it is an error, so a missing NOP is found before it costs a device run.

Issue distances checked (producer -> first packet that may read the result):
  M0 / M1 / S results 5 (2 as the data of a store)    S.mov #imm 4 (1 as the data of a store)    LS0.ld 5
  SC.mov #imm -> rN 3    SC.mov aN -> rN 5    SC.adds 3    SC.cmpzs -> predicate 2    pointer post-increment 1 (2 -> SC.adds)
  vector load -> store 3    SQ.mov reads its source 3 packets later than other units do (LAT + 3)
Timing follows the layout: in the pack layout one source line = one packet (nop included); in the line layout each
instruction runs after its line's NOPs (8 - cells of them). Labels and .align take no time. A loop's two tail packets
(pack: the two lines after its last instruction, which must be nops; line: the next line's first NOPs) run on every
pass. The distances are the safe ones of docs/PITFALLS.md 4; some device-proven code runs closer than they allow.
A taken branch continues at its target in the next packet; a branch not taken runs on.
Memory is a dict of 32-bit words by byte address; unset words read as 0x5A5A5A5A.

  python -c "from cevax.sim import X; x = X({}).run(open('prog.s').read().splitlines(), layout='line'); print(x.r)"
"""
import re
from .codec import N3_OPS, PRODUCT_MODES, encode
M32 = 0xFFFFFFFF
def s32(v): v &= M32; return v - (1 << 32) if v & 0x80000000 else v
LAT = {"alu": 5, "movi": 4, "ld": 5, "scimm": 3, "scacc": 5, "adds": 3, "pred": 2, "postinc": 1, "vld": 3, "vinc": 2}

STORE_SLACK = {"alu": 3, "movi": 3}             # store data: M0.add -> st at 1 and S.mov #imm -> st at 3 ran right
class XErr(Exception): pass

class X:
    def __init__(self, mem, check=True):
        self.mem = mem; self.r = {}; self.p = {}; self.ready = {}; self.t = 0; self.check = check; self.lci = 0
        self.packets = 0; self.vreg = {}; self.kind = {}
    def _get(self, n, need=True):
        if self.check and need and self.ready.get(n, 0) > self.t:
            raise XErr("read of %s at packet %d, ready at %d (line %d: %s)" % (n, self.t, self.ready[n], self.i, self.cur))
        return self.r.get(n, 0)
    def _set(self, n, v, lat):
        self.r[n] = v & M32; self.ready[n] = self.t + LAT[lat]; self.kind[n] = lat
    def _get_store(self, n):
        """a store reads its data late: an M0 / S result or S.mov #imm was stored correctly 1 / 3 packets after it"""
        if self.check and self.kind.get(n) in STORE_SLACK and self.ready.get(n, 0) - STORE_SLACK[self.kind[n]] <= self.t:
            return self.r.get(n, 0)
        return self._get(n)
    def val(self, tok):
        return int(tok[1:], 0) & M32 if tok.startswith("#") else self._get(tok)
    def load(self, a):
        return self.mem.get(a & M32, 0x5A5A5A5A)
    def run(self, lines, max_packets=50_000_000, entry=0, layout="pack"):
        # code entries: ("LAB", name) / ("INS", text, gap) / ("BR", label, pred, gap); gap = the NOP packets the layout
        # puts between the previous instruction and this one (line layout: the NOPs before it in its line; pack layout:
        # the rest of a line an instruction did not fit in, or that .align skipped)
        code = []; pos = 0
        for l in lines:
            s = l.split("//")[0].strip()
            if not s: continue
            if s == ".align":
                if layout == "pack" and pos: code.append(("GAP", 8 - pos)); pos = 0
                continue
            if s.endswith(":"): code.append(("LAB", s[:-1])); continue
            if s.startswith(".mem") or s.startswith(".cells"): raise XErr("raw cells cannot be simulated: %s" % l)
            m = re.match(r"SQ\.br\{(nt|t)\}\s+([A-Za-z_]\w*)(?:\s*,\s*\?(\w+))?$", s)
            n = 4 if m else 2 if s.startswith("SQ.bkrep") else None
            if n is None:
                op = s.split()[0]
                # The simulator accepts spaces around commas in product operands.
                source = re.sub(r"\s*,\s*", ",", s) if op in PRODUCT_MODES else s
                try: n = len(encode(source, 0x10000, {}))
                except Exception as exc:
                    if op in N3_OPS or op in PRODUCT_MODES:
                        raise XErr("cannot encode %s" % s) from exc
                    n = 2
            if layout == "line": gap = 8 - n
            else:
                gap = 8 - pos if pos + n > 8 else 0
                pos = (0 if pos + n > 8 else pos) + n
                if pos >= 8: pos = 0
            code.append(("BR", m.group(2), m.group(3) or "always", gap) if m else ("INS", s, gap))
        labels = {c[1]: i for i, c in enumerate(code) if c[0] == "LAB"}
        self.code = code
        i = entry; loop = None
        while i < len(code):
            c = code[i]; self.i = i
            if c[0] == "LAB": i += 1; continue
            if c[0] == "GAP": self.t += c[1]; self.packets += c[1]; i += 1; continue
            self.cur = c[1] if c[0] == "INS" else "branch %s %s" % (c[1], c[2])
            self.t += c[-1]; self.packets += c[-1]
            if c[0] == "BR":
                take = c[2] == "always" or self.p.get(c[2], False)
                if self.check and c[2] != "always" and self.ready.get(c[2], 0) > self.t:
                    raise XErr("branch on %s too early (line %d)" % (c[2], i))
                self.t += 1; self.packets += 1
                if take:
                    if loop: raise XErr("branch inside a hardware loop (line %d)" % i)
                    i = labels[c[1]]; continue
                i += 1; continue
            s = c[1]
            if s == "halt": break
            m = re.match(r"(\S+)\s*(.*)$", s); op, rest = m.group(1), m.group(2)
            args = [a.strip() for a in rest.split(",")] if rest else []
            pred = None
            if args and args[-1].startswith("?"): pred = args[-1][1:]; args = args[:-1]
            if op == "SQ.bkrep":
                end = labels[args[1]]
                last = next(k for k in range(end + 1, len(code)) if code[k][0] not in ("LAB", "GAP"))
                if last == next(k for k in range(i + 1, len(code)) if code[k][0] not in ("LAB", "GAP")):
                    raise XErr("a one-instruction loop body does not loop (line %d)" % i)
                loop = [i + 1, last, self.lci]; self.t += 1; self.packets += 1; i += 1; continue
            self.do(op, args, pred)
            self.t += 1; self.packets += 1
            if self.packets > max_packets: raise XErr("runaway (more than %d packets)" % max_packets)
            if loop and i == loop[1]:
                need = 2; k = i + 1                              # the two packets after the end: NOPs only
                while need > 0 and k < len(code):
                    e = code[k]
                    if e[0] == "GAP": need -= min(need, e[1])
                    elif e[0] != "LAB":
                        need -= min(need, e[-1])
                        if need > 0:
                            if e[:2] != ("INS", "nop"): raise XErr("loop tail is not two nops (line %d)" % k)
                            need -= 1
                    k += 1
                if loop[2] > 0: loop[2] -= 1; self.t += 2; self.packets += 2; i = loop[0]; continue
                loop = None
            i += 1
        return self
    # ---- semantics
    def _ptr(self, a):
        m = re.match(r"\((r\d)\)(\+)?$", a)
        if not m: raise XErr("address form %s" % a)
        return m.group(1), bool(m.group(2))
    def do(self, op, a, pred):
        g, v = self._get, self.val
        if op == "nop": return
        if op in ("S.mov", "S.mov{u}", "S.mov{11}", "S.mov{11,u}", "S.mov{21}", "S.mov{21,u}"):
            self._set(a[1], v(a[0]), "movi")
        elif op in ("SC.mov", "SC.mov{22}"):
            if a[0].startswith("#"): self._set(a[1], v(a[0]), "scimm")
            else: self._set(a[1], g(a[0]), "scacc")
        elif op == "SQ.mov":                                     # the sequencer reads early: LAT + 3
            if self.check and self.ready.get(a[0], 0) + 3 > self.t:
                raise XErr("SQ.mov reads %s at packet %d, needs %d (line %d)" % (a[0], self.t, self.ready[a[0]] + 3, self.i))
            self.lci = g(a[0])
        elif op in ("M0.add", "M1.add", "M0.add{b15}", "M1.add{b15}", "M0.add{18}", "M0.add{32}", "M1.add{32}"):
            self._set(a[2], g(a[0]) + v(a[1]), "alu")
        elif op in ("M0.sub", "M1.sub", "M0.sub{b15}", "M1.sub{b15}"):
            self._set(a[2], g(a[0]) - v(a[1]), "alu")
        elif op in ("M0.abs", "M0.abs{dw}"): self._set(a[1], abs(s32(g(a[0]))), "alu")
        elif op == "M0.neg": self._set(a[1], -s32(g(a[0])), "alu")
        elif op in PRODUCT_MODES:
            def h(t, sign):
                x = g(t[:-1]); x = (x >> 16) & 0xFFFF if t[-1] == "h" else x & 0xFFFF
                return x - 0x10000 if sign == "s" and x & 0x8000 else x
            first, second = PRODUCT_MODES[op]
            acc = g(a[2]) if ".mac" in op else 0
            self._set(a[2], acc + h(a[0], first) * h(a[1], second), "alu")
        elif op.startswith("S.shift{dw,"):
            n = s32(v(a[1])); x = g(a[0])
            if n >= 0: r = x << n
            elif "ar" in op: r = s32(x) >> -n
            else: r = (x & M32) >> -n
            self._set(a[2], r, "alu")
        elif op in ("S.and", "S.or", "S.xor"):
            x, y = g(a[0]), g(a[1])
            self._set(a[1], {"S.and": x & y, "S.or": x | y, "S.xor": x ^ y}[op], "alu")
        elif op.startswith("SC.cmpzs"):
            z = s32(g(a[0])) == 0
            self.p[a[1]] = z if "{eq}" in op else not z; self.ready[a[1]] = self.t + LAT["pred"]
        elif op in ("SC.index{1}", "SC.index{2}", "SC.index{4}", "SC.diff"):
            x, y = g(a[0]), g(a[1])
            scale = {"SC.index{1}": 1, "SC.index{2}": 2, "SC.index{4}": 4}
            self._set(a[2], x - y if op == "SC.diff" else x * scale[op] + y, "adds")
        elif op in ("SC.adds", "SC.adds{8}", "SC.adds{18}", "SC.adds{32}", "SC.subs{8}", "SC.subs{18}"):
            if self.check and self.kind.get(a[0]) == "postinc" and self.ready.get(a[0], 0) + 1 > self.t:
                raise XErr("SC.adds reads %s at packet %d after post-increment, needs %d (line %d: %s)" % (
                    a[0], self.t, self.ready[a[0]] + 1, self.i, self.cur))
            delta = v(a[1])
            self._set(a[2], g(a[0]) + (-delta if op.startswith("SC.subs") else delta), "adds")
        elif op in ("LS0.ld{dw}", "LS0.ld{dw,u}"):
            rn, inc = self._ptr(a[0]); p = g(rn); self._set(a[1], self.load(p), "ld")
            if inc: self._set(rn, p + 4, "postinc")
        elif op in ("VA.vsqax{8op}", "VA.vsqacx{8op}"):
            src, dst = (arg.split("[")[0] for arg in a)
            g(src)
            accumulate = op == "VA.vsqacx{8op}"
            if accumulate: g(dst)
            if src not in self.vreg or (accumulate and dst not in self.vreg):
                raise XErr("uninitialized IQ vector in %s" % self.cur)
            old = self.vreg[dst] if accumulate else [0] * 16
            if len(self.vreg[src]) != 16 or len(old) != 16:
                raise XErr("expected 16 IQ lanes in %s" % self.cur)
            result = []
            for j, word in enumerate(self.vreg[src]):
                real = ((word & 0xFFFF) ^ 0x8000) - 0x8000
                imag = (((word >> 16) & 0xFFFF) ^ 0x8000) - 0x8000
                result.append((old[j] + real * real + imag * imag) & M32)
            self.vreg[dst] = result
            self._set(dst, 0, "alu")
        elif op == "LS0.vlddw{8dw}":                              # 16 words
            m = re.match(r"\((r\d)\)(\+s0)?$", a[0]); p = g(m.group(1))
            self._set(a[1].split("[")[0], 0, "vld")
            self.vreg[a[1].split("[")[0]] = [self.load(p + 4 * i) for i in range(16)]
            if m.group(2): self._set(m.group(1), p + g("s0"), "vinc")
        elif op == "LS0.vstdw{8dw}":
            m = re.match(r"\((r\d)\)(\+s0)?$", a[1]); p = g(m.group(1)); vr = a[0].split("[")[0]; g(vr)
            if p & 63: raise XErr("unaligned vector store at 0x%X (line %d)" % (p, self.i))
            for i, w_ in enumerate(self.vreg[vr]): self.mem[(p + 4 * i) & M32] = w_ & M32
            if m.group(2): self._set(m.group(1), p + g("s0"), "vinc")
        elif op == "LS0.st{dw}":
            rn, inc = self._ptr(a[1]); p = g(rn); val = self._get_store(a[0])
            if self.check and pred and self.ready.get(pred, 0) > self.t: raise XErr("predicate %s too early" % pred)
            if pred is None or self.p.get(pred, False):          # a store whose predicate is false does nothing,
                self.mem[p & M32] = val & M32                    # not even the post-increment
                if inc: self._set(rn, p + 4, "postinc")
        else:
            raise XErr("not simulated: %s %s" % (op, ",".join(a)))
