// vec_copy.s - Vector load + store: LS0.vlddw{8dw} reads 32 bytes; the 64-byte store writes them twice (no stride setting).
// input:  0x63100 = 0x01234567,0x89ABCDEF,0xFEDCBA98,0x76543210,0x00000001,0x80000000,0x7FFFFFFF,0xFFFFFFFF,0x10101010,0x20202020,0x30303030,0x40404040,0x50505050,0x60606060,0x70707070,0xA5A5A5A5
// expect: 0x40 = 0x01234567,0x89ABCDEF,0xFEDCBA98,0x76543210,0x00000001,0x80000000,0x7FFFFFFF,0xFFFFFFFF,0x01234567,0x89ABCDEF,0xFEDCBA98,0x76543210,0x00000001,0x80000000,0x7FFFFFFF,0x00063120
S.mov #0x1B,modg
SC.lbf #0x1,vux
nop
VB.vlbf #0x0F,vsatmod
VB.vlbf #0x0,vrndx
VB.vlbf #0x0,vrndv
SC.mov #0x63100,r0                   // source
SC.mov #0x40,r5                      // destination
nop
nop
LS0.vlddw{8dw} (r0)+,vi0[0]   // vi0 := 32 bytes at 0x63100, in both units; r0 += 32
nop
nop
LS0.vstdw{8dw} vi0[0],(r5)   // 64 bytes -> 0x40..0x7F
nop
nop
SC.mov #0x7C,r5
nop
nop
LS0.st{dw} r0,(r5)                   // word 0x7C := r0 (0x00063120)
