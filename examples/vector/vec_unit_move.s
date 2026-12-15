// vec_unit_move.s - VB.vmova{4op,vu0|vu1}: write one vector unit at a time; the 64-byte store writes unit 0 then unit 1.
// expect: 0x40 = 0x11110000,0x11110001,0x11110002,0x11110003,0x0BAD0BAD,0x0BAD0BAD,0x0BAD0BAD,0x0BAD0BAD,0x22220000,0x22220001,0x22220002,0x22220003,0x0BAD0BAD,0x0BAD0BAD,0x0BAD0BAD,0x0BAD0BAD
S.mov #0x1B,modg
SC.lbf #0x1,vux
nop
VB.vlbf #0x0F,vsatmod
VB.vlbf #0x0,vrndx
VB.vlbf #0x0,vrndv
SC.mov #0x40,r5
S.mov #0xBAD0BAD,a0
nop
nop
VB.vmova{1op} a0,vc0
nop
nop
VB.vfill{8op,dw} vc0,vi4[0]   // vi4 := 0x0BAD0BAD
S.mov #0x11110000,a0
S.mov #0x11110001,a1
S.mov #0x11110002,a2
S.mov #0x11110003,a3
S.mov #0x22220000,a8
S.mov #0x22220001,a9
S.mov #0x22220002,a10
S.mov #0x22220003,a11
nop
nop
VB.vmova{4op,vu0} a0,vi4[0]   // unit 0: elements 0..3 := a0..a3
VB.vmova{4op,vu1} a8,vi4[0]   // unit 1: elements 0..3 := a8..a11
nop
nop
LS0.vstdw{8dw} vi4[0],(r5)   // 64 bytes -> 0x40..0x7F
