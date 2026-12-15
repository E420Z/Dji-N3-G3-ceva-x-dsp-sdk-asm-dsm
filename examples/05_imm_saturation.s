// 05_imm_saturation.s - 32-bit immediates (signed and {u}). After reset stores saturate: 0x89ABCDEF is stored as 0x7FFFFFFF.
// expect: 0x40 = 0x7FFFFFFF,0x7FFFFFFF,-,0x7FFFFFFF
SC.mov #0x40,r5
S.mov #0x89ABCDEF,a1
S.mov{u} #0x89ABCDEF,a2
LS0.st{dw} a1,(r5)+
LS0.st{dw} a2,(r5)+
SC.adds r5,#0x4,r5
LS0.st{dw} a1,(r5)+
