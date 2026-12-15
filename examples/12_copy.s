// 12_copy.s - Copy 8 words with a hardware loop (load, wait, store).
// input:  0x63100 = 0x11111111,0x22222222,0x33333333,0x44444444,0x89ABCDEF,0xFFFFFFFF,0x80000000,0x7FFFFFFF
// expect: 0x40 = 0x11111111,0x22222222,0x33333333,0x44444444,0x89ABCDEF,0xFFFFFFFF,0x80000000,0x7FFFFFFF,-
S.mov #0x1B,modg            // store saturation off (else bit-31 words store as 0x7FFFFFFF)
SC.mov #0x63100,r0
SC.mov #0x40,r5
S.mov #0x7,a2
nop
nop
SQ.mov a2,lci0
nop
nop
SQ.bkrep lci0,last
LS0.ld{dw,u} (r0)+,a3
nop
nop
last:
LS0.st{dw} a3,(r5)+
