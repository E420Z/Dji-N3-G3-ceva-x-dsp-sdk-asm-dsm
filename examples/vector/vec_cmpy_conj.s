// vec_cmpy_conj.s - VA.vmpyxp{8op,conj}: x * conj(y) on packed 16-bit complex (re low, im high); vps0 = 8 shifts by 11.
// input:  0x63100 = 0x01000300,0x0300FE00,0x00000400,0x04000000,0xFDD00150,0x012007F0,0xFF20FCB0,0x066000A0,0x05000200,0xFC000100,0x00000400,0x00000400,0x0120FCF0,0xFF500040,0xFC1002D0,0x0090FE60
// expect: 0x00040 = 0xFE600160,0xFF60FE40,0x00000200,0x02000000,0x00A7FF30,0x00B70026,0xFE0FFF44,0xFEA90052,0xFE600160,0xFF60FE40,0x00000200,0x02000000,0x00A7FF30,0x00B70026,0xFE0FFF44,0xFEA90052
S.mov #0x1B,modg
SC.lbf #0x1,vux
nop
VB.vlbf #0x0F,vsatmod
VB.vlbf #0x0,vrndx
VB.vlbf #0x0,vrndv
VB.vlbf #0x8,vps0   // product shift 8
VB.vlbf #0x3,vmsn0   // as in vec_mpy: signed
SC.mov #0x63100,r0                   // x
SC.mov #0x63120,r1                   // y
SC.mov #0x40,r5
S.mov #0xBAD0BAD,a0
nop
nop
VB.vmova{1op} a0,vc0
nop
nop
VB.vfill{8op,dw} vc0,vi4[0]   // marker 0x0BAD0BAD
LS0.vlddw{8dw} (r0),vi1[0]
LS0.vlddw{8dw} (r1),vi2[0]
nop
nop
VA.vmpyxp{8op,conj} vi1[0],vi2[0],vi4[0]
nop
nop
LS0.vstdw{8dw} vi4[0],(r5)   // 64 bytes -> 0x40..0x7F
