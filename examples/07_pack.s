// 07_pack.s - Pack layout: three stores in one 16-byte line (execution order = source order).
// layout: pack
// expect: 0x40 = 1,2,3,-
SC.mov #0x40,r5
S.mov #0x1,a1
S.mov #0x2,a2
S.mov #0x3,a3
.align
LS0.st{dw} a1,(r5)+
LS0.st{dw} a2,(r5)+
LS0.st{dw} a3,(r5)+
