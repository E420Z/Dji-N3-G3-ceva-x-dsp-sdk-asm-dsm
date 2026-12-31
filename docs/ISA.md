# Instruction set reference

The core is a CEVA-X family DSP: a VLIW machine with a scalar side (address unit, two multiply/ALU units, a
move/shift unit, two load/store units, a sequencer) and two vector units. Its `version` register
(`SC.mov version,rN`) reads `0x4500131F`.

Tags: **[device]** means the instruction ran on the hardware and the result was checked; the example named in
`examples/` is the test. **[encoding]** means the encoding is known but its behavior was not checked separately.

## 1. Execution model

* Code is a stream of **16-bit cells**, stored little-endian. An instruction is 1 to 4 cells. Long immediates and
  absolute addresses use an `F8xx` prefix cell.
* **Line reversal.** A 16-byte line (8 cells) executes **from its highest-address cell down to its lowest**. Lines
  execute upward. The execution-order (logical) address of the memory cell at byte address `m` is
  `(m & ~0xF) | (0xE - (m & 0xF))`; the mapping is its own inverse (`cevax.lmap`). Inside a multi-cell instruction, the
  opcode cell runs first, so it sits at the higher address.
  This document and the tools write cells in **execution order** unless they say "memory order".
* A **packet** is the set of instructions that issue together. Bit 14 of an instruction's opcode cell means "the packet
  continues": the next instruction, or an extension cell, belongs to the same packet. Several instructions in one
  packet need different units (see PITFALLS.md, packets).
* **A taken branch cancels the cells below it in its own line**, because those would have run after it. A safe halt is
  `3007` (a branch to itself) alone in an all-NOP line. That is what `halt` and the assembler's line layout produce.
* Eight 4-cell `SC.mov #imm32` back to back stalled the core. Space them with NOPs; the line layout does this already.

### Units (instruction prefixes)

| prefix | unit |
|---|---|
| `SC` | scalar / address unit: r0-r7, g0-g7, compares, pointer arithmetic, core-register access |
| `S` | move / shift unit: immediates, shifts, logic, mode registers |
| `M0`, `M1` | multiply / ALU units |
| `LS0`, `LS1` | load / store units (LS1 loads only for vectors) |
| `SQ` | sequencer: loops, branches, calls, interrupts, `nop` |
| `VA`, `VB`, `VM` | vector units: multiplies (VA), ALU / moves / shifts (VB), others (VM) |

### Registers

* `r0`-`r7`: address registers, 32-bit. `g0`-`g7`: general registers.
* `a0`-`a15`: accumulators. `aNl` / `aNh` are the 16-bit halves the multipliers read.
* Predicates: `prg0`-`prg2`, `prs0`-`prs3`, `pr0`-`pr3`. Loop counter: `lci0`.
* Modes: `modg`, `mod0`-`mod4`, `modu0`-`modu3`, `modp`, `modpb`. Steps: `s0`-`s3`. Stack pointer: `sp`.
* Vector: `vi0`-`vi11`, `vo0`-`vo3`, `vc0`-`vc3`, `vpr0`-`vpr2`, `modv0`-`modv2`. See VECTOR.md.

## 2. Instructions

### Constants and pointers

| syntax | cells | effect | status |
|---|---|---|---|
| `SC.mov #imm32,REG` / `SC.mov{12} #imm12,REG` | `F80p hi16 B3B4/B3B5 X` (or 2 cells `B3B4/B3B5 X` for 12-bit imm) | REG := imm. p = imm >> 28; hi16 = (imm >> 12) & 0xFFFF; `B3B5` when imm bit 11 is set; X = (imm & 0x7FF) << 5 \| R. R: r0-r7 = 0-7, g0-g7 = 8-15, modu0-3 = 16-19, mod4 = 22, mod3 = 23, s0-s3 = 24-27, mod0 = 28, mod1 = 29, mod2 = 30, sp = 31. `SC.mov #0x63100,r0` = `F800 0063 B3B4 2000` | [device] r0-r7, g, s0 |
| `S.mov #imm32,aN` / `S.mov{u} #imm32,aN` | `F8xx hi 8DEC/8DED pay` | aN := imm32, signed or `{u}` unsigned. Prefix = `F800` \| ((imm >> 27) & 0x1F); hi = (imm >> 11) & 0xFFFF; opcode `8DEC` \| ((imm >> 10) & 1); pay = ((imm >> 8) & 3) << 14 \| u << 13 \| 1 << 12 \| N << 8 \| (imm & 0xFF). `S.mov #0x89ABCDEF,a1` = `F811 3579 8DED 51EF` | [device] 01, 05, 06 |
| `SC.adds rA,#imm,rD` | 1 cell, e.g. `0455` = r5 += 4 | rD := rA + imm (6-bit immediate) | [device] 05 |
| `SC.mov aN,rM` / `aN,gM` / `aN,sp` | 1 cell (`0F10` = a0 -> r1) or 2 cells (`B3D8`, `aN << 5 \| R`) | accumulator -> address/general/sp register | [device] |
| `SC.mov r/g,r/g` / `S.mov aS,aD` | 1 cell (`0E00 \| dst<<4 \| src` for r0-7/g0-7; `1300 \| D<<4 \| S` for a0-15) | register-to-register move | [device] |

### Loads and stores (32-bit words, byte addresses)

| syntax | cells | effect | status |
|---|---|---|---|
| `LS0.ld{dw} (rN),aM` / `(rN)+` | 1 cell (`4214` = (r2) -> a4) or 2 cells | aM := word at rN; `+` then rN += 4 | [device] 10, 11, 12 |
| `LS0.ld{dw,u} (rN)+,aM` | `8720 8646` (r0 -> a3) | as above, unsigned | [device] |
| `LS0.st{dw} aY,(rN)` / `(rN)+` | 1 cell for a0-a7: `4800 \| 0x40·inc \| (N >> 1) << 4 \| (N & 1) << 3 \| Y`; `4869` = a1 -> (r5)+ | word at rN := aY | [device] all examples |
| `LS0.st{dw} rY,(rN)` / `gY,(rN)` | 1 cell (`5E28` = r0 -> (r5)) | store an address or general register | [device] |
| `LS0.st{dw} aY,(rN)+,?PRED` | `8x38 pay`: PRED in opcode bits 8-10 (prs0-3 = 0-3, prg0-2 = 4-6); `8638 026E` = a1 -> (r5)+ if prg2 | store only if PRED is true. If false, nothing is stored and rN is not incremented | [device] 02 |

### Arithmetic

| syntax | cells | effect | status |
|---|---|---|---|
| `M0.add aA,aB,aD` / `M0.sub aA,aB,aD` | `89E6 X`, X = add·0x4000 \| D << 8 \| B << 4 \| A (`4131` = a1 + a3 -> a1) | full 32-bit add / subtract (aD := aA - aB) | [device] 01, 10 |
| `M0.add aA,#imm,aD` / `M0.sub aA,#imm,aD` | `89E9 X` / `89E8 X` | add / subtract an 8-bit immediate | [device] 03 |
| `M1.add`, `M1.sub` | as M0 on the second unit | | [encoding] |
| `M0.mac` / `M1.mac` | `89CC pay` / `8BCC pay` | aD += aA.half × aB.half, low 32 bits. Both units support `{su}` and `{uu}` in the SDK. Plain signed `M0.mac` uses mode 0. | [device] 11, 21 and N3 samples below |
| `M0.mpy` / `M1.mpy` | `89D8 pay` / `8BD8 pay` | aD := aA.half × aB.half, low 32 bits. Both units accept signed, `{su}`, `{us}` and `{uu}`. | [device] 21 and N3 samples below |
| `M0.mpy{2b} aAl,aBl,aD` | `89E4 pay` | **two byte lanes**, not a 16-bit multiply: (byte 1 × byte 1) << 16 \| (byte 0 × byte 0) | [device] 21 |
| `M0.abs{dw} aA,aD` / `M0.neg aA,aD` | `89EA pay` / 2 cells | absolute value / negate | [device] abs |
| `S.shift{dw,ar} aA,#imm,aD` | `8DCE pay`, imm -64..63 | 32-bit shift: **positive = left, negative = arithmetic right** | [device] 20 |
| `S.shift{dw,ar} aN,#imm,aN` | 1 cell `1Axy` (x = imm -8..7, y = N) | the same, in place | [device] 20 |
| `S.shift{dw,lg} aA,#imm,aD` | 2 cells | logical: right shifts fill with zeros | [device] |
| `S.and aS,aD` / `S.or aS,aD` / `S.xor aS,aD` | 1 cell (`17DS`, `1EDS` for xor) | aD := aD op aS, 32-bit. Note the destination is the second register | [device] 21 |

**Halfword products.** For operands `aAx,aBy,aD`, each suffix selects the low (`l`) or high (`h`) half.
Payload bits 3–0, 7–4 and 11–8 hold A, B and D. Bits 14 and 15 select the low halves of A and B when set.
Bits 13 and 12 independently select unsigned A and unsigned B. For example, `89D8 1465` is
`M0.mpy{su} a5h,a6h,a4`. With a5 = `05FC4BAE` and a6 = `B202A8E4`, N3 returned `042943F8`.
Treating both halves as signed gives `FE2D43F8`.

The [DJI Goggles N3 firmware 01.00.0900 observations](https://github.com/MangoLambda/xc-dsp-toolbox/blob/168fdb5bdfa47b044ca59e036aa7164e3c58f459/findings/n3/product-samples.csv)
cover 285 trials of 120 standalone or isolated encodings. The sign choice is unique for 119.
`89D8 E200` uses the same half twice, so exchanging the sign roles gives the same product.
The SDK generalizes register fields within the observed modes. These trials address the destination's
low word only. They leave flags, upper accumulator bits, latency and parallel issue open.

### Compares, predicates, loops, branches

| syntax | cells | effect | status |
|---|---|---|---|
| `SC.cmpzs{eq} rN,PRED` / `{neq}` | 1 cell (`0962` = r2 -> prg2) | PRED := (rN == 0) / (rN != 0) | [device] 02 |
| `S.cmp{eq} aN,#0x0,prP` | `8DC6`, `P << 8 \| N` (P = 0-3, N = 0-15) | prP := (aN == 0) | [device] |
| `SC.tsts{bit} g1,#0x1D,prs0` | `B3D4 03A9` | prs0 := bit 29 of g1 | [device] |
| `SQ.mov aN,lci0` | `9E80 pay`, pay = N << 10 \| `9F` | lci0 := aN. The low 5 bits of pay are a predicate; `1F` = always | [device] 03 |
| `SQ.bkrep lci0,LABEL` | `9C40 \| (d/2 >> 9)`, `(d/2 & 0x1FF) << 7 \| 07`, d = LABEL - pc, 0..0xFFE | hardware loop over the instructions up to and including the one at `LABEL`, run **lci0 + 1 times**. Loop rules: PITFALLS.md | [device] 03, 10-14 |
| `SQ.modlci lci0<<1+1` | `3C84` | lci0 := 2·lci0 + 1 | [device] 04 |
| `SQ.br{nt\|t[,dsN]} ADDR[,?PRED]` | `F800`, `ADDR >> 15`, `9B00 \| t << 5 \| ADDR[14:10]`, `ADDR[9:1] << 7 \| ds << 5 \| P` | absolute branch, any direction. P: pr0-3 = 0-3, prs0-3 = 10-13, prg0-2 = 14-16, always = 1F. `{t}` / `{nt}` is the static prediction; optional `{ds1}` `{ds2}` `{ds4}` delay slots | [device] |
| `SQ.call{t[,dsN]} ADDR` | `F800`, `ADDR >> 15`, `9B60 \| ADDR[14:10]`, `ADDR[9:1] << 7 \| ds << 5 \| 1F` | absolute call (optional `{ds1}` `{ds2}` `{ds4}` delay slots) | [device] |
| `SQ.brr{..} LABEL[,?PRED]` / `SQ.callr{..}` | 2 cells `9A80/9AA0/9AE0`, `(d/2) << 7 \| ds << 5 \| P` (d = 0..0x3FE); or 4 cells `{..,ext}`: `F8xx YYYY`, `9A80 \| sub << 5 \| lo14[13:9]`, `lo14[8:0] << 7 \| ds << 5 \| P` (38-bit signed halfword displacement relative to `F8xx`, forward or backward) | PC-relative branch / call; `{ds1}` `{ds2}` `{ds4}` delay slots | [device] 4-cell `{ext}` forward & backward; short halt `3007` |
| `SQ.ret` / `LS0.push lr` / `LS0.pop lr` | `3C1F` / `5C90` / `5C10` (1 cell each) | return from subroutine / push & pop link register | [device] |
| `SQ.dint` / `SQ.eint` | `9C80 0000` / `9C80 0001` | disable / enable interrupts | [device] |
| `SQ.set #0x3F,imask` / `SQ.rst #0x0F,ipendt` | `9E00 083F` / `9E00 610F` | set interrupt mask bits / clear pending bits | [device] |

### Modes and core registers

| syntax | cells | effect | status |
|---|---|---|---|
| `S.mov #imm16,modg` | `8DE2 imm` | modg := imm. **`S.mov #0x1B,modg` turns store saturation off** (PITFALLS.md 1) | [device] 06 |
| `SC.out{dw,cpm} gN,(rM)` / `SC.in{dw,cpm} (rM),gN` | `B3B9 pay` / `B3B8 pay` | write / read a core register in the cpm space at address rM (CORE.md) | [device] 30, 31 |
| `SC.mov modp,rN` / `SC.mov modpb,rN` | 2 cells | read the interrupt mask / pending registers | [device] |

### Other cells

`nop` = `3CA0` · `halt` = `3007` (branch to itself).

## 3. Not known yet

* A readable cycle counter: none found. The profiler registers (cpm 0x308 / 0x30C) read 0.
* Floating point: none usable.
