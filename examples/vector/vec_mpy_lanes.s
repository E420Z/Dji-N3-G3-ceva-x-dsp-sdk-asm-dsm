// vec_mpy_lanes.s - VA.vmpy{8op} vi1[2]l,vi2[0]h: [k] = start element, l / h = start half.
// input:  0x63100 = 0x00020001,0x00080004,0x00200010,0x00800040,0x02000100,0x08000400,0x20001000,0x00034000,0x01010100,0x01030102,0x01050104,0x01070106,0x01090108,0x010B010A,0x010D010C,0x010F010E
// expect: 0x40 = 0x00001010,0x00002040,0x000040C0,0x00008200,0x00010500,0x00020C00,0x00041C00,0x00084000,0x00001010,0x00002040,0x000040C0,0x00008200,0x00010500,0x00020C00,0x00041C00,0x00084000
S.mov #0x1B,modg
SC.lbf #0x1,vux
nop
VB.vlbf #0x0F,vsatmod
VB.vlbf #0x0,vrndx
VB.vlbf #0x0,vrndv
VB.vlbf #0x0,vps0   // product shift 0, as in vec_mpy
VB.vlbf #0x3,vmsn0   // as in vec_mpy
SC.mov #0x63100,r0                   // A
SC.mov #0x63120,r1                   // B
SC.mov #0x40,r5
nop
nop
LS0.vlddw{8dw} (r0),vi1[0]
LS0.vlddw{8dw} (r1),vi2[0]
nop
nop
VA.vmpy{8op} vi1[2]l,vi2[0]h,vi4[0]
nop
nop
LS0.vstdw{8dw} vi4[0],(r5)   // 64 bytes -> 0x40..0x7F
