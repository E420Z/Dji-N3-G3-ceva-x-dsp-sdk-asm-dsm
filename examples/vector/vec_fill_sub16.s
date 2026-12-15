// vec_fill_sub16.s - Scalar -> vector broadcast (VB.vmova + VB.vfill) and VB.vsub16{8op} (16-bit lane-wise subtract).
// input:  0x63100 = 0x00050004,0x00050000,0x00000001,0x12345678,0x00030001,0x80038001,0x7FFF7FFF,0x00100010,0x01000100,0xFFFFFFFF,0x00040002,0x10001000,0x00030000,0xABCD1234,0x00080008,0x00200040
// expect: 0x40 = 0x00020003,0x0002FFFF,0xFFFD0000,0x12315677,0x00000000,0x80008000,0x7FFC7FFE,0x000D000F,0x00020003,0x0002FFFF,0xFFFD0000,0x12315677,0x00000000,0x80008000,0x7FFC7FFE,0x000D000F
S.mov #0x1B,modg
SC.lbf #0x1,vux
nop
VB.vlbf #0x0F,vsatmod
VB.vlbf #0x0,vrndx
VB.vlbf #0x0,vrndv
SC.mov #0x63100,r0                   // A
SC.mov #0x40,r5                      // result
S.mov #0x30001,a0                    // the scalar: high lane 3, low lane 1
nop
nop
VB.vmova{1op} a0,vc0   // vc0 := a0
nop
nop
VB.vfill{8op,dw} vc0,vi2[0]   // vi2 := 16 x 0x00030001
LS0.vlddw{8dw} (r0),vi1[0]   // vi1 := A
nop
nop
VB.vsub16{8op} vi1[0],vi2[0],vi4[0]   // vi4 := vi1 - vi2 per 16-bit lane
nop
nop
LS0.vstdw{8dw} vi4[0],(r5)   // 64 bytes -> 0x40..0x7F
