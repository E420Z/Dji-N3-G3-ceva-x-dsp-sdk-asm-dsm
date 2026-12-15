// 11_dot.s - Dot product with M0.mac in a hardware loop.
// input:  0x63100 = 1,2,3,4,5,6,7,8
// expect: 0x40 = 1,5,14,30,55,91,140,204,-
S.mov #0x1B,modg            // store saturation off
SC.mov #0x63100,r0
SC.mov #0x63100,r2
SC.mov #0x40,r5
S.mov #0x0,a1
S.mov #0x7,a2
nop
nop
SQ.mov a2,lci0
nop
nop
SQ.bkrep lci0,last
LS0.ld{dw,u} (r0)+,a3
LS0.ld{dw,u} (r2)+,a4
nop
nop
M0.mac a3l,a4l,a1
nop
nop
last:
LS0.st{dw} a1,(r5)+
