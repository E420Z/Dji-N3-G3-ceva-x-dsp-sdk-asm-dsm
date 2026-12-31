"""codec.py - encode and decode single instructions of the N3's DSP.

Cells are 16-bit words. An instruction is 1 to 4 cells, given here in EXECUTION order (opcode cell first). How cells
sit in memory (the line-reversal rule) is layout.py's business.

  encode(text, pc=0, labels=None) -> [cells]       raises EncodeError
  decode(cells, i=0, pc=0)        -> (text, ncells) the instruction starting at cells[i]

Sources of encodings, tried in this order:
  1. formulas in this file: nop, halt, 32-bit immediates (SC.mov #imm,reg / S.mov #imm,aN), S.mov #imm,modg,
     SQ.mov aN,lci0, absolute branches and calls, short forward branches, hardware loops (SQ.bkrep), predicated stores;
  2. fixed.py: exact texts with one known encoding;
  3. forms.py: instruction forms as bit layouts.
"""
import re
from .forms import FORMS
from .fixed import FIXED
from .n3 import scalar_forms

NOP, HALT = 0x3CA0, 0x3007
M32 = 0xFFFFFFFF

class EncodeError(ValueError):
    pass

# ---- registers and predicates
VU_REGS = {**{"r%d" % k: k for k in range(8)}, **{"g%d" % k: 8 + k for k in range(8)},
           **{"modu%d" % k: 16 + k for k in range(4)}, "mod4": 22, "mod3": 23, **{"s%d" % k: 24 + k for k in range(4)},
           "mod0": 28, "mod1": 29, "mod2": 30, "sp": 31}
VU_NAMES = {v: k for k, v in VU_REGS.items()}
BR_PRED = {"": 0x1F, **{"pr%d" % k: k for k in range(4)}, **{"prs%d" % k: 0x10 + k for k in range(4)},
           **{"prg%d" % k: 0x14 + k for k in range(3)}}
BR_PRED_NAME = {v: k for k, v in BR_PRED.items() if k}
ST_PRED = {**{"prs%d" % k: k for k in range(4)}, **{"prg%d" % k: 4 + k for k in range(3)}}   # 8x38 store family
ST_PRED_NAME = {v: k for k, v in ST_PRED.items()}

VLBF = {"vps0": 0xC6, "vmsn0": 0xAC, "vsatmod": 0xC2, "vrndx": 0xCA, "vrndv": 0x9E}   # VB.vlbf #imm,field: BFF5 ffii
VLBF_NAME = {v: k for k, v in VLBF.items()}
VB_ALU = {"vadd16": (0xBFE4, 0x4000), "vsub16": (0xBFE4, 0xC000), "vadd32": (0xBFE4, 0x0000), "vsub32": (0xBFE4, 0x8000),
          "vxor": (0xBFE6, 0x4000), "vand": (0xBFE5, 0x8000)}          # {8op} viA,viB,viD: opcode, second-cell base
VB_ALU_NAME = {v: k for k, v in VB_ALU.items()}

def vreg(s):
    """vi0..vi11 -> 0..11, vo0..vo3 -> 12..15 (the 4-bit vector register field)"""
    m = re.match(r"v([io])(\d+)$", s.lower())
    if not m: return None
    n = int(m.group(2)) + (12 if m.group(1) == "o" else 0)
    return n if (m.group(1) == "i" and int(m.group(2)) < 12) or (m.group(1) == "o" and int(m.group(2)) < 4) else None

def vname(n):
    return "vi%d" % n if n < 12 else "vo%d" % (n - 12)

def imm(s):
    return int(s, 0) & M32

def norm(t):
    """canonical text: single spaces, lower-case, immediates without leading zeros"""
    t = re.sub(r"\s+", " ", t.strip())
    t = re.sub(r"\s*,\s*", ",", t)
    return re.sub(r"0x0+([0-9a-f])", r"0x\1", t.lower())

# ---- forms
KIND_RE = {"": r"a(\d+)", "ah": r"a(\d+)([lh])", "r": r"r(\d)", "g": r"g(\d)", "i": r"#(-?(?:0x[0-9a-fA-F]+|\d+))",
           "vi": r"vi(\d+)\[0\]", "vo": r"vo(\d+)\[0\]", "vc": r"vc(\d+)", "p": r"(prs\d|prg\d|pr\d)"}
KIND_FMT = {"": "a%d", "r": "r%d", "g": "g%d", "vi": "vi%d[0]", "vo": "vo%d[0]", "vc": "vc%d"}

KIND_RE["sc"] = r"([a-z]+\d*)"

class Form:
    def __init__(self, name, pat, variants, strict_word=False):
        self.strict_word = strict_word
        self.name, self.pat, self.variants = name, pat, variants
        self.ops = []; rx = ""; self.parts = []
        for tok in re.split(r"(\{[A-Z]\w*(?::\w+)?\})", pat):
            if tok.startswith("{"):
                nm, _, kind = tok[1:-1].partition(":")
                self.ops.append((nm, kind)); rx += KIND_RE[kind]; self.parts.append((nm, kind))
            else:
                rx += re.escape(tok); self.parts.append(tok)
        self.vb = name.startswith("VB_")
        if self.vb: rx = rx.replace(KIND_RE["vi"], r"(v[io]\d+)\[0\]")
        self.rx = re.compile("^" + rx + "$", re.I)
        for v in variants:                         # the bits no operand sets, per cell
            mask = [0xFFFF] * v["n"]
            for fl in v["fields"].values():
                for j, c, b, inv in fl: mask[c] &= ~(1 << b)
            for bits, tab in v["cats"].values():
                for c, b in bits: mask[c] &= ~(1 << b)
            v["mask"] = mask
            v["nfixed"] = sum(bin(m).count("1") for m in mask)

    def values(self, m):
        vals = {}; g = 1
        for nm, kind in self.ops:
            if kind == "ah":
                vals[nm] = int(m.group(g)); vals[nm + "_h"] = 1 if m.group(g + 1).lower() == "h" else 0; g += 2
            elif kind == "i":
                value = int(m.group(g), 0); g += 1
                if self.strict_word and not -(1 << 31) <= value <= M32:
                    return None
                vals[nm] = value & M32
            elif kind == "sc":
                reg = VU_REGS.get(m.group(g).lower()); g += 1
                if reg is None: return None
                vals[nm] = reg
            elif kind == "p": vals[nm] = m.group(g).lower(); g += 1
            elif kind == "vi" and self.vb:
                v = vreg(m.group(g)); g += 1
                if v is None: return None
                vals[nm] = v
            else: vals[nm] = int(m.group(g)); g += 1
        return vals

    @staticmethod
    def fits(v, vals):
        for k, k0 in v.get("same", {}).items():
            if vals.get(k) != vals.get(k0): return False
        for k, x in vals.items():
            if k in v.get("same", {}): continue
            if isinstance(x, str):
                if k not in v["cats"] or x not in v["cats"][k][1]: return False
                continue
            if x > M32: return False
            fl = v["fields"].get(k)
            if fl is None:
                if x: return False
                continue
            js = {j for j, c, b, inv in fl}; top = max(js)
            for j in range(32):
                if j in js: continue
                want = (x >> top) & 1 if k in v["signed"] and j > top else 0
                if (x >> j) & 1 != want: return False
        return True

    @staticmethod
    def build(v, vals):
        cells = list(v["fixed"])
        for k, fl in v["fields"].items():
            x = vals.get(k, 0)
            for j, c, b, inv in fl:
                if ((x >> j) & 1) ^ inv: cells[c] |= 1 << b
        for k, (bits, tab) in v["cats"].items():
            val = tab[vals[k]]
            for q, (c, b) in enumerate(bits):
                if (val >> q) & 1: cells[c] |= 1 << b
        return cells

    def encode(self, text, in_packet=False):
        m = self.rx.match(text)
        if not m: return None
        vals = self.values(m)
        if vals is None: return None
        for v in self.variants:
            if not in_packet and v["fixed"][0] & 0x4000 and v["n"] == 2 and any(w["n"] == 2 and not w["fixed"][0] & 0x4000
                                                                                for w in self.variants): continue
            if self.fits(v, vals): return self.build(v, vals)
        return None

    def decode(self, v, cells):
        vals = {}
        for k, fl in v["fields"].items():
            x = 0
            for j, c, b, inv in fl: x |= (((cells[c] >> b) & 1) ^ inv) << j
            if k in v["signed"]:
                top = max(j for j, c, b, inv in fl)
                if (x >> top) & 1: x |= (M32 << top) & M32
            vals[k] = x
        for k, k0 in v.get("same", {}).items(): vals[k] = vals.get(k0, 0)
        for k, (bits, tab) in v["cats"].items():
            val = sum(((cells[c] >> b) & 1) << q for q, (c, b) in enumerate(bits))
            name = next((n for n, w in tab.items() if w == val), None)
            if name is None: return None
            vals[k] = name
        out = ""
        for p in self.parts:
            if isinstance(p, str): out += p; continue
            nm, kind = p
            if kind == "i": out += "#0x%X" % vals.get(nm, 0)
            elif kind == "sc":
                if vals[nm] not in VU_NAMES: return None
                out += VU_NAMES[vals[nm]]
            elif kind == "p": out += vals[nm]
            elif kind == "ah": out += "a%d%s" % (vals.get(nm, 0), "h" if vals.get(nm + "_h", 0) else "l")
            elif kind == "vi" and self.vb: out += vname(vals.get(nm, 0)) + "[0]"
            else: out += KIND_FMT[kind] % vals.get(nm, 0)
        return out

_FORMS = [Form(*f) for f in FORMS]
_N3 = [Form(*f, strict_word=True) for f in scalar_forms()]
N3_OPS = {f.name for f in _N3} | {"VA.vsqax{8op}", "VA.vsqacx{8op}"}

# The 16 x 16 products share M0.mac's register and half selectors. Only add
# unit/operation/sign combinations covered by the N3 product measurements.
_MAC = next(f for f in _FORMS if f.name == "mac")
PRODUCT_MODES = {"M0.mac": "ss"}
for _op, _head, _modes in (("M0.mpy", 0x89D8, (0, 1, 2, 3)), ("M1.mpy", 0x8BD8, (0, 1, 2, 3)),
                           ("M0.mac", 0x89CC, (1, 3)), ("M1.mac", 0x8BCC, (1, 3))):
    for _mode in _modes:
        _name = _op + ("", "{su}", "{us}", "{uu}")[_mode]
        PRODUCT_MODES[_name] = ("ss", "su", "us", "uu")[_mode]
        _variant = dict(_MAC.variants[0], fixed=(_head, _mode << 12))
        _FORMS.append(Form(_name, _MAC.pat.replace("M0.mac", _name), [_variant]))

_DECODE_FORMS = _FORMS + _N3
_FIXED = {norm(t): list(c) for t, c in FIXED.items()}
_FIXED_REV = {tuple(c): t for t, c in FIXED.items()}

# ---- formulas
DS_FLAGS = {"": 0, "ds1": 1, "ds2": 2, "ds4": 3}
DS_NAMES = ("", "ds1", "ds2", "ds4")

def enc_vu(val, reg, parallel=False):
    """SC.mov #imm32,reg: prefix, high 16 bits, opcode (bit 11 of the value in its low bit), low 11 bits | register"""
    op = (0xB3B5 if val & 0x800 else 0xB3B4) | (0x4000 if parallel else 0)
    return [0xF800 | ((val >> 28) & 0xF), (val >> 12) & 0xFFFF, op, ((val & 0x7FF) << 5) | reg]

def enc_movacc(val, n, u, parallel=False):
    """S.mov{u} #imm32,aN (u = 1: unsigned) / S.mov #imm32,aN"""
    pay = (((val >> 8) & 3) << 14) | (u << 13) | (1 << 12) | (n << 8) | (val & 0xFF)
    op = (0x8DEC | ((val >> 10) & 1)) | (0x4000 if parallel else 0)
    return [0xF800 | ((val >> 27) & 0x1F), (val >> 11) & 0xFFFF, op, pay]

def enc_br(addr, pred="", taken=False, call=False, ds=0, parallel=False):
    """SQ.br{nt|t[,dsN]} ADDR[,?pred] / SQ.call{t[,dsN]} ADDR: absolute, any 32-bit even address"""
    op = (0x9B60 if call else 0x9B00 | (0x20 if taken else 0)) | (0x4000 if parallel else 0)
    return [0xF800, (addr >> 15) & 0xFFFF, op | ((addr >> 10) & 0x1F),
            (((addr >> 1) & 0x1FF) << 7) | ((ds & 3) << 5) | BR_PRED[pred]]

def enc_brr_ext(disp, pred="", taken=True, call=False, ds=0, parallel=False):
    """4-cell signed PC-relative SQ.brr{nt|t,ext[,dsN]} / SQ.callr{t,ext[,dsN]} (relative to F8xx cell)"""
    if disp & 1: raise EncodeError("branch displacement must be even: %d" % disp)
    units = (disp >> 1) & ((1 << 38) - 1)
    lo14 = units & 0x3FFF; ext24 = (units >> 14) & 0xFFFFFF
    sub = 0x60 if call else (0x20 if taken else 0x00)
    op = (0x9A80 | sub | ((lo14 >> 9) & 0x1F)) | (0x4000 if parallel else 0)
    return [0xF800 | ((ext24 >> 16) & 0xFF), ext24 & 0xFFFF, op,
            ((lo14 & 0x1FF) << 7) | ((ds & 3) << 5) | BR_PRED[pred]]

def target(tok, labels):
    if labels and tok in labels: return labels[tok]
    try: return int(tok, 0)
    except ValueError: raise EncodeError("unknown label %s" % tok)

def encode(text, pc=0, labels=None, in_packet=False):
    t = re.sub(r"\s+", " ", text.strip())
    parallel = False
    if t.startswith("||"):
        parallel = True; t = t[2:].strip()
    tl = t.lower()
    if tl in ("nop", "sq.nop"): return [NOP]
    if tl == "halt": return [HALT]
    m = re.match(r"SC\.mov #(\S+),(\w+)$", t, re.I)
    if m and m.group(2).lower() in VU_REGS: return enc_vu(imm(m.group(1)), VU_REGS[m.group(2).lower()], parallel)
    m = re.match(r"SC\.mov\{12\} #(\S+),(\w+)$", t, re.I)
    if m and m.group(2).lower() in VU_REGS:
        v = imm(m.group(1))
        if v > 0xFFF: raise EncodeError("12-bit immediate out of range: %s" % t)
        op = (0xB3B5 if v & 0x800 else 0xB3B4) | (0x4000 if parallel else 0)
        return [op, ((v & 0x7FF) << 5) | VU_REGS[m.group(2).lower()]]
    m = re.match(r"SC\.mov a(\d+),(\w+)$", t, re.I)
    if m and int(m.group(1)) < 32 and m.group(2).lower() in VU_REGS and not re.match(r"[rg]\d$", m.group(2), re.I):
        return [0xB3D8, (int(m.group(1)) << 5) | VU_REGS[m.group(2).lower()]]
    m = re.match(r"S\.mov #(\S+),modg$", t, re.I)
    if m and imm(m.group(1)) <= 0xFFFF: return [0x8DE2, imm(m.group(1))]
    m = re.match(r"S\.mov(\{u\})? #(\S+),a(\d+)$", t, re.I)
    if m and int(m.group(3)) < 16: return enc_movacc(imm(m.group(2)), int(m.group(3)), 1 if m.group(1) else 0, parallel)
    m = re.match(r"S\.cmp\{eq\} a(\d+),#(\S+),pr([0-3])$", t, re.I)
    if m and int(m.group(1)) < 16 and imm(m.group(2)) == 0:
        return [0x8DC6, (int(m.group(3)) << 8) | int(m.group(1))]
    m = re.match(r"SQ\.mov a(\d+),lci0$", t, re.I)
    if m and int(m.group(1)) < 32: return [0x9E80, (int(m.group(1)) << 10) | 0x9F]     # predicate 1F = always
    m = re.match(r"SQ\.(br|call)\{([^}]*)\} (\w+)(?:,\?(\w+))?$", t, re.I)
    if m:
        is_call = m.group(1).lower() == "call"
        flags = [f.lower() for f in m.group(2).split(",") if f]
        taken = "t" in flags
        if not is_call and not ("t" in flags or "nt" in flags): raise EncodeError("SQ.br needs {t} or {nt}: %s" % t)
        if is_call and "t" not in flags: raise EncodeError("SQ.call needs {t}: %s" % t)
        ds_f = [f for f in flags if f not in ("t", "nt")]
        if len(ds_f) > 1 or (ds_f and ds_f[0] not in DS_FLAGS): raise EncodeError("unknown branch flag: %s" % t)
        ds = DS_FLAGS[ds_f[0]] if ds_f else 0
        pred = (m.group(4) or "").lower()
        if is_call and pred: raise EncodeError("SQ.call does not take a predicate: %s" % t)
        return enc_br(target(m.group(3), labels), pred, taken, is_call, ds, parallel)
    m = re.match(r"SQ\.(brr|callr)\{([^}]*)\} (\w+)(?:,\?(\w+))?$", t, re.I)
    if m:
        is_call = m.group(1).lower() == "callr"
        flags = [f.lower() for f in m.group(2).split(",") if f]
        is_ext = "ext" in flags; taken = "nt" not in flags
        ds_f = [f for f in flags if f not in ("t", "nt", "ext")]
        if len(ds_f) > 1 or (ds_f and ds_f[0] not in DS_FLAGS): raise EncodeError("unknown branch flag: %s" % t)
        ds = DS_FLAGS[ds_f[0]] if ds_f else 0
        tgt = target(m.group(3), labels); disp = tgt - pc
        pred = (m.group(4) or "").lower()
        if is_ext: return enc_brr_ext(disp, pred, taken, is_call, ds, parallel)
        if disp < 0 or disp > 0x3FE or disp & 1:
            raise EncodeError("short branch needs 0 <= target - pc <= 0x3FE (use {...,ext} for long/backward): %s" % t)
        op0 = (0x9AE0 if is_call else (0x9AA0 if taken else 0x9A80)) | (0x4000 if parallel else 0)
        return [op0, ((disp // 2) << 7) | (ds << 5) | BR_PRED[pred]]
    m = re.match(r"SQ\.bkrep lci0,(\w+)$", t, re.I)
    if m:
        disp = target(m.group(1), labels) - pc                 # to the loop's last instruction
        if disp < 0 or disp > 0xFFE or disp & 1: raise EncodeError("loop end out of range (0..0xFFE bytes): %s" % t)
        return [0x9C40 | ((disp // 2) >> 9), (((disp // 2) & 0x1FF) << 7) | 0x07]
    m = re.match(r"(LS0\.st\{dw\} \S+?),\?(prs\d|prg\d)$", t, re.I)
    if m:                                                      # predicated store: the 8x38 form, predicate in bits 8-10
        base = encode(m.group(1), pc, labels, in_packet=True)
        if len(base) != 2 or base[0] & 0xF8FF != 0x8038:
            for f in _FORMS:
                r = None
                if f.rx.match(m.group(1)):
                    vals = f.values(f.rx.match(m.group(1)))
                    r = next((f.build(v, vals) for v in f.variants if v["n"] == 2 and v["fixed"][0] == 0x8738 and f.fits(v, vals)), None)
                if r: base = r; break
        if len(base) != 2 or base[0] & 0xF8FF != 0x8038: raise EncodeError("no predicated form: %s" % t)
        return [(base[0] & ~0x0700) | (ST_PRED[m.group(2).lower()] << 8), base[1]]
    m = re.match(r"VB\.vshift\{8op,(ar|lg)\} (v[io]\d+)\[0\],vc([0-3]),(v[io]\d+)\[0\]$", t, re.I)
    if m and vreg(m.group(2)) is not None and vreg(m.group(4)) is not None:
        return [0xBFD9, 0x8000 | int(m.group(3)) << 13 | vreg(m.group(4)) << 9 | vreg(m.group(2)) << 5 | 0x1C
                | (m.group(1).lower() == "lg")]
    m = re.match(r"VB\.(vadd16|vsub16|vadd32|vsub32|vxor|vand)\{8op\} (v[io]\d+)\[0\],(v[io]\d+)\[0\],(v[io]\d+)\[0\]$", t, re.I)
    if m and None not in (vreg(m.group(2)), vreg(m.group(3)), vreg(m.group(4))):
        op, base = VB_ALU[m.group(1).lower()]; A, B, D = vreg(m.group(2)), vreg(m.group(3)), vreg(m.group(4))
        c1 = base | (B & 3) | ((B >> 2) & 1) << 13 | 0x1C | A << 5 | D << 9
        return [op, c1] if B < 8 else [op | 0x4000, c1, 0x3808]       # B >= 8: extension cell 3808 carries B bit 3
    m = re.match(r"VB\.vlbf #(\S+),(\w+)$", t, re.I)
    if m and m.group(2).lower() in VLBF and imm(m.group(1)) <= 0xFF:
        return [0xBFF5, VLBF[m.group(2).lower()] << 8 | imm(m.group(1))]
    c = _FIXED.get(norm(t))
    if c: return list(c)
    for f in _FORMS:
        r = f.encode(t, in_packet)
        if r: return r
    if not parallel:
        compact = re.sub(r"\s*,\s*", ",", t)
        for f in _N3:
            r = f.encode(compact)
            if r: return r
    raise EncodeError("no encoding for: %s" % t)

# ---- decoding
def decode(cells, i=0, pc=0):
    """-> (text, n): the instruction at cells[i] (execution order); unknown cells come back as '.cells XXXX'"""
    c0 = cells[i]; rest = len(cells) - i
    if c0 == NOP: return "nop", 1
    if c0 == HALT: return "halt", 1
    if c0 & 0xFF00 == 0xF800 and rest >= 4:
        hi, op, lo = cells[i + 1], cells[i + 2], cells[i + 3]
        par = "|| " if op & 0x4000 else ""
        op_b = op & ~0x4000
        if c0 & 0xFFF0 == 0xF800 and op_b in (0xB3B4, 0xB3B5):
            val = ((c0 & 0xF) << 28) | (hi << 12) | ((1 if op_b == 0xB3B5 else 0) << 11) | (lo >> 5)
            reg = VU_NAMES.get(lo & 0x1F, "?%d" % (lo & 0x1F))
            return "%sSC.mov #0x%X,%s" % (par, val, reg), 4
        if c0 & 0xFFE0 == 0xF800 and op_b & 0xFFFE == 0x8DEC:
            val = ((c0 & 0x1F) << 27) | (hi << 11) | ((op_b & 1) << 10) | (((lo >> 14) & 3) << 8) | (lo & 0xFF)
            return "%sS.mov%s #0x%X,a%d" % (par, "{u}" if lo & 0x2000 else "", val & M32, (lo >> 8) & 0xF), 4
        if c0 == 0xF800 and (op_b & 0xFFC0 == 0x9B00 or op_b & 0xFFE0 == 0x9B60):
            addr = ((hi & 0xFFFF) << 15) | ((op_b & 0x1F) << 10) | (((lo >> 7) & 0x1FF) << 1)
            ds = (lo >> 5) & 3; pred = lo & 0x1F
            fl = ",".join(x for x in ("t" if (op_b & 0xFFE0 == 0x9B60 or op_b & 0x20) else "nt", DS_NAMES[ds]) if x)
            if op_b & 0xFFE0 == 0x9B60: return "%sSQ.call{%s} 0x%X" % (par, fl, addr), 4
            p = "" if pred == 0x1F else ",?" + BR_PRED_NAME.get(pred, "p%d" % pred)
            return "%sSQ.br{%s} 0x%X%s" % (par, fl, addr, p), 4
        if op_b & 0xFF80 == 0x9A80 and ((op_b >> 5) & 3) in (0, 1, 3):
            ext24 = ((c0 & 0xFF) << 16) | hi
            lo14 = ((op_b & 0x1F) << 9) | ((lo >> 7) & 0x1FF)
            full = (ext24 << 14) | lo14
            if ext24 & 0x800000: full -= 1 << 38
            tgt = (pc + full * 2) & M32
            sub = (op_b >> 5) & 3; ds = (lo >> 5) & 3; pred = lo & 0x1F
            mnem = "callr" if sub == 3 else "brr"
            fl = ",".join(x for x in ("t" if sub in (1, 3) else "nt", "ext", DS_NAMES[ds]) if x)
            p = "" if pred == 0x1F else ",?" + BR_PRED_NAME.get(pred, "p%d" % pred)
            return "%sSQ.%s{%s} 0x%X%s" % (par, mnem, fl, tgt, p), 4
    if rest >= 2:
        c1 = cells[i + 1]
        if c0 & ~0x4000 in (0xB3B4, 0xB3B5) and not (
                c0 & 0x4000 and rest >= 3 and cells[i + 2] & 0xFC00 == 0x3800):
            par = "|| " if c0 & 0x4000 else ""
            val = ((1 if (c0 & ~0x4000) == 0xB3B5 else 0) << 11) | (c1 >> 5)
            reg = VU_NAMES.get(c1 & 0x1F, "?%d" % (c1 & 0x1F))
            return "%sSC.mov{12} #0x%X,%s" % (par, val, reg), 2
        if c0 == 0xB3D8 and (c1 & 0x1F) in VU_NAMES and (c1 & 0x1F) >= 16 and not (c1 & 0xFC00):
            return "SC.mov a%d,%s" % ((c1 >> 5) & 0x1F, VU_NAMES[c1 & 0x1F]), 2
        if c0 == 0x8DC6 and not (c1 & 0xFCF0):
            return "S.cmp{eq} a%d,#0x0,pr%d" % (c1 & 0xF, (c1 >> 8) & 3), 2
        if c0 == 0x8DE2: return "S.mov #0x%X,modg" % c1, 2
        if c0 & ~0x4000 in (0xBFE4, 0xBFE5, 0xBFE6) and c1 & 0x1C == 0x1C:
            ext = c0 & 0x4000
            if not ext or (rest >= 3 and cells[i + 2] == 0x3808):
                name = VB_ALU_NAME.get((c0 & ~0x4000, c1 & 0xC000))
                if name:
                    B = (c1 & 3) | ((c1 >> 13) & 1) << 2 | (8 if ext else 0)
                    return "VB.%s{8op} %s[0],%s[0],%s[0]" % (name, vname((c1 >> 5) & 0xF), vname(B), vname((c1 >> 9) & 0xF)), 3 if ext else 2
        if c0 == 0xBFD9 and c1 & 0x801E == 0x801C:
            return "VB.vshift{8op,%s} %s[0],vc%d,%s[0]" % ("lg" if c1 & 1 else "ar", vname((c1 >> 5) & 0xF), (c1 >> 13) & 3,
                                                       vname((c1 >> 9) & 0xF)), 2
        if c0 == 0xBFF5 and (c1 >> 8) in VLBF_NAME: return "VB.vlbf #0x%X,%s" % (c1 & 0xFF, VLBF_NAME[c1 >> 8]), 2
        if c0 == 0x9E80 and c1 & 0x3FF == 0x9F: return "SQ.mov a%d,lci0" % (c1 >> 10), 2
        if c0 & 0xFFF8 == 0x9C40:
            disp = (((c0 & 7) << 9) | (c1 >> 7)) * 2
            if c1 & 0x7F == 0x07: return "SQ.bkrep lci0,0x%X" % (pc + disp), 2
        if c0 & ~0x4000 in (0x9A80, 0x9AA0, 0x9AE0):
            par = "|| " if c0 & 0x4000 else ""
            op_b = c0 & ~0x4000
            disp = (c1 >> 7) * 2; ds = (c1 >> 5) & 3; pred = c1 & 0x1F
            fl = ",".join(x for x in ("nt" if op_b == 0x9A80 else "t", DS_NAMES[ds]) if x)
            p = "" if pred == 0x1F else ",?" + BR_PRED_NAME.get(pred, "p%d" % pred)
            return "%sSQ.%s{%s} 0x%X%s" % (par, "callr" if op_b == 0x9AE0 else "brr", fl, pc + disp, p), 2
        if c0 & 0xF8FF == 0x8038 and (c0 >> 8) & 7 != 7:       # predicated store
            txt, n = decode([0x8738, c1], 0, pc)
            if n == 2 and txt.startswith("LS0.st"): return "%s,?%s" % (txt, ST_PRED_NAME[(c0 >> 8) & 7]), 2
    for n in (3, 2, 1):                                        # exact known encodings
        if rest >= n and tuple(cells[i:i + n]) in _FIXED_REV: return _FIXED_REV[tuple(cells[i:i + n])], n
    best = None
    for f in _DECODE_FORMS:
        for v in f.variants:
            n = v["n"]
            if n > rest: continue
            if all(cells[i + k] & v["mask"][k] == v["fixed"][k] for k in range(n)):
                if best is None or (n, v["nfixed"]) > (best[2]["n"], best[2]["nfixed"]): best = (f, n, v)
    if best:
        txt = best[0].decode(best[2], cells[i:i + best[1]])
        # An unsuffixed SC.adds with a 3-bit displacement packs into one cell.
        if txt and best[0].name == "adds" and best[1] == 2 and cells[i + 1] >> 10 < 8:
            txt = txt.replace("SC.adds ", "SC.adds{8} ")
        if txt is not None: return txt, best[1]
    return ".cells %04X" % c0, 1
