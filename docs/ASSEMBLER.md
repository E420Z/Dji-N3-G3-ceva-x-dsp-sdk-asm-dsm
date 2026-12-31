# Assembler, disassembler and simulator

## Source syntax

```
// a comment (also ';;' starts one)
label:                       // a label on its own line
SC.mov #0x40,r5              // one instruction per line; '#' starts an immediate
S.mov #0x1B,modg ; nop       // ';' separates instructions on one line
.align                       // pack layout: start a new 16-byte line
.cells 3CA0 3CA0             // raw cells in execution order
.mem 3CA0 3CA0               // raw cells in memory order (as a memory dump shows them)
nop                          // 3CA0
halt                         // 3007: a branch to itself, the end of a program
```

Immediates are decimal or `0x` hex. Negative shift counts can be written as `#-3` or `#0xFFFFFFFD`. Branch, call and
loop targets are labels or absolute addresses.

## Layouts

* **line** (default): one instruction per 16-byte line. It runs last in its line, after NOPs, so every instruction is
  followed by at least four NOP packets. This is slow but safe: it hides most latencies (PITFALLS.md 4) and the
  hardware-loop tail rule.
* **pack**: instructions back to back in execution order. An instruction never straddles a line; the rest of a line
  is filled with NOPs. Here you schedule the NOPs yourself.

`--base ADDR` is the program-memory address of the image's first byte. Absolute branches and calls (`SQ.br`,
`SQ.call`) use it, so assemble for the address the code will run from.

## Tools

```
python cevasm.py SOURCE.s [-o OUT.bin] [--hex] [--list] [--layout line|pack] [--base ADDR] [--allow-loop-tail]
python cevasm.py -e "INSTR; INSTR; ..." [options]
python cevadis.py IMAGE.bin [--base ADDR] [--start OFF] [--length N] [--all]
python cevadis.py --hex "CELL CELL ..."              # cells in memory order
```

* The image format is 16-bit little-endian cells in memory order, starting at offset 0, padded to whole lines.
* `cevasm.py` stops with an error if a hardware loop breaks the tail rule (PITFALLS.md 5), unless
  `--allow-loop-tail` is given.
* `cevadis.py` hides NOP-only rows unless `--all` is given. Addresses are execution-order (logical) addresses, the
  ones branches use.

## What the encoder covers

The assembler accepts operand combinations according to the field layouts.
For exact encodings tested on **DJI Goggles N3 firmware 01.00.0900**, see
[N3 hardware evidence](N3.md). Assembly success alone does not establish hardware behavior.

Formulas, for every operand value:

* `SC.mov #imm32,REG` / `SC.mov{12} #imm12,REG` (r, g, s, mod, modu, sp); `SC.mov aN,sp`; `S.mov[{u}] #imm32,aN`; `S.mov #imm16,modg`; `S.cmp{eq} aN,#0x0,prP`
* `SQ.mov aN,lci0`, `SQ.bkrep lci0,LABEL`, `SQ.br{t|nt[,dsN]} ADDR[,?PRED]`, `SQ.call{t[,dsN]} ADDR`, `SQ.brr` / `SQ.callr` (2-cell short and 4-cell signed `{..,ext}` PC-relative), optional leading `|| ` for VLIW parallel bit `0x4000` on extended forms
* predicated stores `LS0.st{dw} aY,(rN)[+],?PRED`
* `VB.vadd16/vsub16/vadd32/vsub32/vxor/vand{8op}` and `VB.vshift{8op,ar|lg}` on any vi / vo registers;
  `VB.vlbf #imm,vps0|vmsn0|vsatmod|vrndx|vrndv`

Instruction forms, with operand fields (`cevax/forms.py`; `{x}` = any register of that kind):

```
LS0.ld{dw} (r),a   (r)+,a          LS0.ld{dw,u} (r),a   (r)+,a
LS0.st{dw} a|r|g,(r)   a|r|g,(r)+
M0.add / M0.sub  a,a,a   a,#imm,a  M1.add / M1.sub  a,a,a
M0.mpy / M1.mpy  aNl|h,aNl|h,a     optional {su}, {us}, {uu}
M0.mac  aNl|h,aNl|h,a              optional {su}, {uu}
M1.mac  aNl|h,aNl|h,a              requires {su} or {uu}
M0.mpy{2b}  aNl|h,aNl|h,a
M0.abs{dw} a,a    M0.neg a,a       S.and / S.or / S.xor  a,a
S.shift{dw,ar|lg} a,#imm,a         SC.adds r,#imm,r
SC.cmpzs{eq|neq} r,PRED            SC.mov a,r|g   r|g,r|g   S.mov a,a
LS0.vlddw{8dw} (r)|(r)+|(r)+s0,vi  (r)+s0,vo     LS1.vlddw{8dw} (r)|(r)+s0,vi
LS0.vstdw{8dw} vi,(r)|(r)+s0       vo,(r)+s0
VB.vfill{8op,dw} vc,vi             VB.vmovi #imm,vc
VA.vmpyxp{8op,conj} vi,vi,vi
```

Exact encodings that ran on the hardware (`cevax/fixed.py`): core-register access (`SC.in/out{dw,cpm}`,
`SC.tsts{bit}`, `SC.mov modp|modpb,rN`), interrupt control (`SQ.dint`, `SQ.eint`, `SQ.set #0x3F,imask`,
`SQ.rst #0x0F,ipendt`), `SQ.ret`, `LS0.push lr`, `LS0.pop lr`, `SQ.modlci lci0<<1+1`, `SC.lbf` (vux, stride0, stride1), `VB.vmova` forms, `VA.vmpy` forms and
`LS0.vstdw{8dw,concat}`.

Anything else: `.cells` / `.mem`. The disassembler decodes all of the above and prints `.cells XXXX` for unknown cells.

## Python API

```python
import cevax
cevax.encode(text, pc=0, labels=None)     # -> [cells], execution order; raises cevax.EncodeError
cevax.decode(cells, i=0, pc=0)            # -> (text, ncells) for the instruction at cells[i]
prog = cevax.assemble(src, layout="line", base=0)
prog.mem          # {memory byte offset: cell}
prog.listing      # [(logical offset, cells, text)]
prog.labels       # {name: logical offset}
prog.loop_problems
cevax.image(prog)                          # memory-order cells
cevax.disassemble(cells, base=0, show_nops=False)   # -> [(address, cells, text)]
cevax.lmap(addr)                           # memory <-> execution-order address within a line
```

## Simulator (`cevax/sim.py`)

`X(mem).run(lines, layout="line"|"pack")` runs single-issue scalar code with the layout's timing (pack: one source
line = one packet; line: each instruction after its line's NOPs). It uses 32-bit semantics, labels,
`SQ.bkrep` loops and `SQ.br{nt|t} LABEL[,?PRED]`. Every register read is checked against the latencies in
PITFALLS.md 4: a read that comes too early raises `XErr` instead of silently using the old value, as the hardware
would. The distances are the safe ones of PITFALLS.md 4, so some tightly scheduled code that works on the
hardware (`examples/13_loop_width.s`) is flagged. The loop rules are checked too.

```python
from cevax.sim import X
src = open("examples/10_sum.s").read().splitlines()
mem = {0x63100 + 4 * i: i + 1 for i in range(8)}
x = X(mem).run(src, layout="line")
print([hex(mem[0x40 + 4 * i]) for i in range(8)], x.packets)
```

It covers the common scalar instructions (moves, add / sub, mac / mpy, shifts, logic, compares, loads and stores) and
the 64-byte vector load / store. See [N3 extensions](N3.md) for explicit widths, scaled address
calculations, IQ power and the limits of the timing model. Other instructions raise `XErr("not simulated: ...")`.
