// 03_loop.s - Hardware loop: SQ.bkrep runs lci0 + 1 times (lci0 = 3: 4 passes), then a marker.
// expect: 0x40 = 1,2,3,4,0x99,-
SC.mov #0x40,r5
S.mov #0x0,a1
S.mov #0x3,a2
S.mov #0x99,a3
nop
nop
SQ.mov a2,lci0
nop
nop
nop
nop
nop
SQ.bkrep lci0,last
M0.add a1,#0x1,a1
last:
LS0.st{dw} a1,(r5)+
LS0.st{dw} a3,(r5)+
