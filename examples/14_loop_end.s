// 14_loop_end.s - The two packets after a loop's last instruction run on every pass; a one-instruction body does not loop.
// Three loops of 8 passes, each followed by counter adds (the assembler refuses this unless --allow-loop-tail).
// layout: pack (assemble with --allow-loop-tail)
// expect: 0x40 = 0x8,0x8,0x8,0x1,0x8,0x8,0x8,0x1,0x1,0x1
S.mov #0x1B,modg
S.mov #0x7,a2
S.mov #0x0,a1
S.mov #0x0,a5
S.mov #0x0,a6
S.mov #0x0,a7
S.mov #0x0,a8
S.mov #0x0,a9
S.mov #0x0,a10
S.mov #0x0,a11
S.mov #0x0,a13
S.mov #0x0,a14
SC.mov #0x40,r5
nop
nop
nop
nop
.align
SQ.mov a2,lci0
nop
nop
.align
SQ.bkrep lci0,endA
nop
nop
nop
nop
endA:
M0.add a1,#0x1,a1
M0.add a5,#0x1,a5
M0.add a6,#0x1,a6
M0.add a7,#0x1,a7
.align
SQ.mov a2,lci0
nop
nop
.align
SQ.bkrep lci0,endB
nop
nop
endB:
M0.add a8,#0x1,a8
M0.add a9,#0x1,a9
M0.add a10,#0x1,a10
M0.add a11,#0x1,a11
.align
SQ.mov a2,lci0
nop
nop
.align
SQ.bkrep lci0,endC
endC:
M0.add a13,#0x1,a13
M0.add a14,#0x1,a14
.align
nop
nop
LS0.st{dw} a1,(r5)+
LS0.st{dw} a5,(r5)+
LS0.st{dw} a6,(r5)+
LS0.st{dw} a7,(r5)+
LS0.st{dw} a8,(r5)+
LS0.st{dw} a9,(r5)+
LS0.st{dw} a10,(r5)+
LS0.st{dw} a11,(r5)+
LS0.st{dw} a13,(r5)+
LS0.st{dw} a14,(r5)+
