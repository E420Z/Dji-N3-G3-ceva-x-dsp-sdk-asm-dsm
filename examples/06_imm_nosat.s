// 06_imm_nosat.s - 05_imm_saturation.s with store saturation switched off first: 0x89ABCDEF is stored exactly.
// expect: 0x40 = 0x89ABCDEF,0x89ABCDEF,-,0x89ABCDEF
S.mov #0x1B,modg            // store saturation off
SC.mov #0x40,r5
S.mov #0x89ABCDEF,a1
S.mov{u} #0x89ABCDEF,a2
LS0.st{dw} a1,(r5)+
LS0.st{dw} a2,(r5)+
SC.adds r5,#0x4,r5
LS0.st{dw} a1,(r5)+
