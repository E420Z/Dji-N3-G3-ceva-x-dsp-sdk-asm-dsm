// 13_loop_width.s - The loop counter is 16 bits wide: lci0 = 0x30001 runs 2 passes. Nest loops for longer counts.
// layout: pack
// expect: 0x40 = 0x2
S.mov #0x1B,modg
S.mov #0x30001,a2
S.mov #0x0,a1
SC.mov #0x40,r5
nop
nop
nop
nop
nop
nop
.align
SQ.mov a2,lci0
nop
nop
.align
SQ.bkrep lci0,last
nop
nop
last:
M0.add a1,#0x1,a1
.align
nop
nop
LS0.st{dw} a1,(r5)
