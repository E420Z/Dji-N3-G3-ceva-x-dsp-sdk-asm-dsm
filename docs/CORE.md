# Memories, DMA, interrupts and core registers

## Memories

| space | range | notes |
|---|---|---|
| program memory | 0x00000-0x3FFFF (byte addresses) | the core's own instruction memory, filled by the program DMA. The stock firmware's program ends near 0x290E0; the space above it is unused. Code runs from here at about one packet per cycle |
| data memory | 0x00000-0x7FFFF (512 KiB) | loads, stores, vector loads and stores. Words 0x14-0x3C and 0x0220, 0x0228, 0x0420-0x0428, 0x0620 change by themselves while the stock firmware's state is live: avoid them |
| external memory | 32-bit bus addresses | reached through the data DMA, and as fetched code (slower: PITFALLS.md 8) |

## Core registers (cpm space)

Written with `SC.out{dw,cpm} gN,(rM)` and read with `SC.in{dw,cpm} (rM),gN`, where rM holds the register's address.
A short form `SC.in{dw,cpm} @offset` reads cpm `mod2 << 8 | offset`; set mod2 back to 0 afterwards.

### Program DMA (external memory -> program memory)

| cpm | meaning |
|---|---|
| 0x08 | source: external address |
| 0x0C | destination: program-memory address |
| 0x10 | size in bytes. Writing it starts the copy; bit 29 reads 1 while busy |

To run code from program memory: copy it with the program DMA, wait until bit 29 of 0x10 reads 0, then
`SQ.call{t} ADDR` or `SQ.br{t} ADDR` into it.

### Data DMA (external memory <-> data memory)

| cpm | meaning |
|---|---|
| 0x1C | external address |
| 0x20 | internal address (data memory, 0..0x7FFFF) |
| 0x24 | write: control \| size in bytes, which starts the copy. Control `0x1C000000` = external -> internal; `0x5C000000` (bit 30 set) = internal -> external. Read: bit 29 = busy, low bits = bytes still to go |

`examples/30_dma_in.s` and `31_dma_out.s` move 256 bytes each way [device]. The DMA runs in the background while the
core computes. Measured speed: external -> data memory about 2.3 GB/s; data memory -> external about 3.3 GB/s.

A wait loop that polls the busy bit in `pack` layout (verified on Sparrow2 / Goggles 3 silicon):

```
// Wait ~12 packets after writing cpm 0x24 (DDMA) or 0x10 (PDMA) before the first poll
// so the DMA engine has asserted busy bit 29 (0x1D).
wait:
SC.in{dw,cpm} (r1),g1           // r1 = 0x24 (or 0x10 for PDMA)
nop                             // SC.in{dw,cpm} -> SC.tsts{bit} requires distance 7 (6 NOPs)
nop
nop
nop
nop
nop
SC.tsts{bit} g1,#0x1D,prs0      // prs0 := busy
nop                             // distance 2 to conditional branch
SQ.br{nt} wait,?prs0
nop
nop
```

With only 3 NOPs (distance 4) after `SC.in{dw,cpm}` in `pack` layout, `SC.tsts{bit}` reads the stale `g1` value and
exits the loop before the DMA finishes.

On Goggles 3 (Sparrow2) cold DSP boot from `0x73340000`, a standalone loader that sets `modg = 0x1B`, points `sp`
into local DMEM (`0x7EFFC`), initializes the vector unit (`vux`, `stride0/1`, `vps0/vmsn0`), and loads PMEM/DMEM
sections via PDMA (`0x08/0x0C/0x10`) and DDMA (`0x1C/0x20/0x24`) runs cleanly without any vendor CPM `0x530..0x590`
writes.

### Other registers

| cpm | value seen after a restart / meaning |
|---|---|
| 0x04 | 0x00040000 |
| 0x18 | 0x00073FDF |
| 0x28 | 1 |
| 0x30 | 0x0014A6B3 |
| 0x250 | 0x0001FFF1. Power mode in bits 1..0. **Do not set them to 3** without a working wake source (PITFALLS.md 7) |
| 0x304 / 0x308 / 0x30C | profiler page: 0xFFFFFFFF / 0 / 0 (FRCC and WAITCNT read 0: no usable cycle counter) |
| 0x1530 / 0x1540 / 0x1550 | region descriptors, 0x1FFFFFFF |

## Interrupts

* **Vector table at program address 0.** The interrupt controller's IRQ enters at P 0x80, and `SQ.trap3` enters at
  P 0x2C0.
* **Masks:** imask = modp bits 8..13 (1 = enabled), imaskt = modpb bits 4..7, ipendt = modpb bits 0..3. Read them with
  `SC.mov modp,rN` / `SC.mov modpb,rN`. Enable with `SQ.set #0x3F,imask` then `SQ.eint`; disable with `SQ.dint`; clear
  pending traps with `SQ.rst #0x0F,ipendt`. A trap with the global enable off goes pending.
* **Interrupt controller:** an ARM GIC-400 at bus address 0x50080000 (distributor 0x50081000, CPU interface
  0x50082000), 288 IDs, one CPU interface. The DSP's accesses to it are secure. A full restart of the core resets it,
  so code that wants interrupts sets it up itself. Example for SPI 0x83: IGROUPR4 bit 3 (group 1), priority 0x20,
  ISENABLER4 bit 3, GICD_CTLR = 2, GICC PMR = 0xFF, BPR = ABPR = 2, GICC_CTLR = 6 [device: taken at P 0x80].
* Handler stores land, and a0 is not banked: save what a handler uses.
* Open: the single imask bit for each source, a handler that returns with `SQ.reti`, and waking from the power mode.
