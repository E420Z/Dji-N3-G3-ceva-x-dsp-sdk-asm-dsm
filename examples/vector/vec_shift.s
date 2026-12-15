// vec_shift.s - VB.vshift{8op,ar|lg} by vc0: + left, - right, ar sign-extends, lg zero-fills, left shifts wrap.
// input:  0x63100 = 0x12345678,0x87654321,0xFFFFFFF0,0x00000010,0x80000000,0x7FFFFFFF,0xFFFFFFFF,0x00000001,0xF0F0F0F0,0x0F0F0F0F,0xDEADBEEF,0x01234567,0xFFFF0000,0x0000FFFF,0xC0000003,0x3000000C
// expect: 0x64000 = 0x01234567,0xF8765432,0xFFFFFFFF,0x00000001,0xF8000000,0x07FFFFFF,0xFFFFFFFF,0x00000000,0xFF0F0F0F,0x00F0F0F0,0xFDEADBEE,0x00123456,0xFFFFF000,0x00000FFF,0xFC000000,0x03000000,0x00000000,0xFFFFFFFF,0xFFFFFFFF,0x00000000,0xFFFFFFFF,0x00000000,0xFFFFFFFF,0x00000000,0xFFFFFFFF,0x00000000,0xFFFFFFFF,0x00000000,0xFFFFFFFF,0x00000000,0xFFFFFFFF,0x00000000,0x56780000,0x43210000,0xFFF00000,0x00100000,0x00000000,0xFFFF0000,0xFFFF0000,0x00010000,0xF0F00000,0x0F0F0000,0xBEEF0000,0x45670000,0x00000000,0xFFFF0000,0x00030000,0x000C0000,0x01234567,0x08765432,0x0FFFFFFF,0x00000001,0x08000000,0x07FFFFFF,0x0FFFFFFF,0x00000000,0x0F0F0F0F,0x00F0F0F0,0x0DEADBEE,0x00123456,0x0FFFF000,0x00000FFF,0x0C000000,0x03000000,0x23456780,0x76543210,0xFFFFFF00,0x00000100,0x00000000,0xFFFFFFF0,0xFFFFFFF0,0x00000010,0x0F0F0F00,0xF0F0F0F0,0xEADBEEF0,0x12345670,0xFFF00000,0x000FFFF0,0x00000030,0x000000C0
S.mov #0x1B,modg
SC.lbf #0x1,vux
nop
VB.vlbf #0x0F,vsatmod
VB.vlbf #0x0,vrndx
VB.vlbf #0x0,vrndv
SC.lbf #0x0C,stride0                 // 64-byte vector loads: unit 1 gets the next 32 bytes (vec_ld_stride)
SC.lbf #0x0,stride1
SC.mov #0x63100,r0                   // A
nop
nop
LS0.vlddw{8dw} (r0),vi1[0]
nop
nop
S.mov #0xFFFFFFFC,a0
nop
nop
VB.vmova{1op} a0,vc0   // shift amount -4
nop
nop
SC.mov #0x64000,r5
VB.vshift{8op,ar} vi1[0],vc0,vi4[0]
nop
nop
LS0.vstdw{8dw} vi4[0],(r5)   // 64 bytes
nop
nop
S.mov #0xFFFFFFE1,a0
nop
nop
VB.vmova{1op} a0,vc0   // shift amount -31
nop
nop
SC.mov #0x64040,r5
VB.vshift{8op,ar} vi1[0],vc0,vi4[0]
nop
nop
LS0.vstdw{8dw} vi4[0],(r5)   // 64 bytes
nop
nop
S.mov #0x10,a0
nop
nop
VB.vmova{1op} a0,vc0   // shift amount 16
nop
nop
SC.mov #0x64080,r5
VB.vshift{8op,lg} vi1[0],vc0,vi4[0]
nop
nop
LS0.vstdw{8dw} vi4[0],(r5)   // 64 bytes
nop
nop
S.mov #0xFFFFFFFC,a0
nop
nop
VB.vmova{1op} a0,vc0   // shift amount -4
nop
nop
SC.mov #0x640C0,r5
VB.vshift{8op,lg} vi1[0],vc0,vi4[0]
nop
nop
LS0.vstdw{8dw} vi4[0],(r5)   // 64 bytes
nop
nop
S.mov #0x4,a0
nop
nop
VB.vmova{1op} a0,vc0   // shift amount 4
nop
nop
SC.mov #0x64100,r5
VB.vshift{8op,ar} vi1[0],vc0,vi4[0]
nop
nop
LS0.vstdw{8dw} vi4[0],(r5)   // 64 bytes
nop
nop
