// 22_no_interlocks.s - No interlocks: dependent instructions back to back read the OLD values.
// layout: pack
// input:  0x63100 = 0x64
// expect: 0x40 = 0x6,0x1E,0x1,-
S.mov #0x1B,modg
SC.mov #0x40,r5
SC.mov #0x63100,r0
S.mov #0x5,a1
.align
M0.add a1,#0x1,a1
M0.add a1,#0x1,a1           // uses the add just before
S.shift{dw,ar} a1,#0x2,a2   // uses a1 = 7 -> 0x1C
S.xor a1,a2                 // 0x1C ^ 7 = 0x1B
LS0.st{dw} a1,(r5)+
LS0.st{dw} a2,(r5)+
.align
LS0.ld{dw,u} (r0)+,a3       // loads 0x64
M0.add a3,#0x1,a3           // uses the load at once
LS0.st{dw} a3,(r5)+
