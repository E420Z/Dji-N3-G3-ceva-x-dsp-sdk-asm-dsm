// 20_shift_unpack.s - S.shift{dw,ar|lg}: direction and sign, sign masks, unpacking words that hold two int16 values.
// expect: 0x40 = 0x23456780,0x1234567,0xFFFFFF83,0xFFFFFFFF,0x0,0xFFFFFF83,0x1234,0xFFFFFC18,0xFFFFFC18,0x1234,-
S.mov #0x1B,modg            // store saturation off
SC.mov #0x40,r5
S.mov #0x12345678,a1
S.mov #0x3E8,a9
S.mov #0x0,a3
M0.sub a3,a9,a3             // a3 = -1000 (a proper negative)
S.shift{dw,ar} a1,#0x4,a2
LS0.st{dw} a2,(r5)+         // +4: left?
S.shift{dw,ar} a1,#0xFFFFFFFC,a2
LS0.st{dw} a2,(r5)+         // -4: right?
S.shift{dw,ar} a3,#0xFFFFFFFD,a4
LS0.st{dw} a4,(r5)+         // -1000 >> 3 = -125 (arithmetic)
S.shift{dw,ar} a3,#0xFFFFFFE1,a4
LS0.st{dw} a4,(r5)+         // sign mask of a negative: -1
S.shift{dw,ar} a1,#0xFFFFFFE1,a4
LS0.st{dw} a4,(r5)+         // sign mask of a positive: 0
S.shift{dw,ar} a3,#0xFFFFFFFD,a3
LS0.st{dw} a3,(r5)+         // 16-bit in-place form: -125
S.mov #0xFC181234,a6        // packed word: high = -1000, low = 0x1234
S.shift{dw,ar} a6,#0x10,a7
S.shift{dw,ar} a7,#0xFFFFFFF0,a7
LS0.st{dw} a7,(r5)+         // low = (w << 16) >> 16
S.shift{dw,ar} a6,#0xFFFFFFF0,a8
LS0.st{dw} a8,(r5)+         // high = w >> 16 (bit 31 is the sign)
S.mov #0x1234FC18,a6        // packed word: high = 0x1234, low = -1000
S.shift{dw,ar} a6,#0x10,a7
S.shift{dw,ar} a7,#0xFFFFFFF0,a7
LS0.st{dw} a7,(r5)+         // low = -1000
S.shift{dw,ar} a6,#0xFFFFFFF0,a8
LS0.st{dw} a8,(r5)+         // high = 0x1234
