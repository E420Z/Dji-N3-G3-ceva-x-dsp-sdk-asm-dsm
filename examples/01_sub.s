// 01_sub.s - 32-bit immediates into accumulators and a subtract in both operand orders.
// expect: 0x40 = 0x16,0x13,0xFFFFFFED,-
SC.mov #0x40,r5
S.mov #0x16,a0
S.mov #0x3,a1
LS0.st{dw} a0,(r5)+
M0.sub a0,a1,a2
LS0.st{dw} a2,(r5)+
M0.sub a1,a0,a3
LS0.st{dw} a3,(r5)+
