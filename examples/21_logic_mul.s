// 21_logic_mul.s - S.xor / S.and, M0.mpy / M0.mpy{2b} / M0.mac with full-size and negative operands.
// expect: 0x40 = 0x1D3B5977,0x10000000,0x12345678,0x6260060,0xFFFFFFEB,0x60C1860,0x626004B,-
S.mov #0x1B,modg            // store saturation off
SC.mov #0x40,r5
S.mov #0x12345678,a1
S.mov #0x0F0F0F0F,a2
S.xor a1,a2                 // a2 ^= a1
LS0.st{dw} a2,(r5)+
S.mov #0x10000000,a9
S.and a1,a9                 // a9 &= a1
LS0.st{dw} a9,(r5)+
S.mov #0x0,a3
S.mov #0x1,a4
M0.sub a3,a4,a3             // a3 = -1
S.mov #0x12345678,a10
S.and a3,a10                // a10 &= -1: unchanged
LS0.st{dw} a10,(r5)+
S.mov #0x1234,a0
S.mov #0x5678,a11
M0.mpy a0l,a11l,a12         // 0x1234 * 0x5678
LS0.st{dw} a12,(r5)+
S.mov #0xFFFD,a0            // low half = -3 as int16
S.mov #0x7,a11
M0.mpy a0l,a11l,a12         // -3 * 7 = -21 (signed x signed)
LS0.st{dw} a12,(r5)+
S.mov #0x1234,a0
S.mov #0x5678,a11
M0.mpy{2b} a0l,a11l,a13     // two byte lanes: 0x12*0x56 << 16 | 0x34*0x78 (not a 16x16 multiply)
LS0.st{dw} a13,(r5)+
M0.mac a0l,a11l,a12         // -21 + 0x1234 * 0x5678
LS0.st{dw} a12,(r5)+
