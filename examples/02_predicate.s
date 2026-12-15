// 02_predicate.s - Compare with zero into a predicate, then a store predicated on it.
// expect: 0x40 = 0x11111111,0x33333333,-
SC.mov #0x40,r5
S.mov #0x11111111,a1
S.mov #0x22222222,a2
S.mov #0x33333333,a3
SC.mov #0x0,r2
SC.cmpzs{eq} r2,prg2
LS0.st{dw} a1,(r5)+,?prg2
SC.mov #0x1,r2
SC.cmpzs{eq} r2,prg2
LS0.st{dw} a2,(r5)+,?prg2
LS0.st{dw} a3,(r5)+
