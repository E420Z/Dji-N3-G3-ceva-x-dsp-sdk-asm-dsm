"""Small offline fixtures. For the full published sample set see check_n3.py."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cevax import decode, encode, EncodeError, assemble, image, disassemble
from cevax.sim import X, XErr


class N3Test(unittest.TestCase):
    def test_product_spacing(self):
        for op, expected in (("M0.mac", 17), ("M0.mpy", 12)):
            for sep in (",", ", ", " \t,  "):
                with self.subTest(op=op, sep=sep):
                    sim = X({})
                    sim.r.update(a0=3 << 16, a1=4 << 16, a2=5)
                    sim.run([op + " " + sep.join(("a0h", "a1h", "a2"))])
                    self.assertEqual(sim.r["a2"], expected)
            with self.assertRaisesRegex(XErr, "cannot encode"):
                X({}).run([op + " a16h, a1h, a2"])

    def test_layouts(self):
        for words, text in [
            ("89E6 C002", "M0.add{b15} a2,a0,a0"),
            ("8BE6 802C", "M1.sub{b15} a12,a2,a0"),
            ("B3C9 09A3", "SC.index{2} r3,g5,r2"),
            ("B3C8 B84E", "SC.diff g6,r2,g6"),
            ("B394 F1C8", "SC.subs{8} g0,#0x3C,g6"),
            ("F390 D82D 3802", "SC.adds{18} g5,#0x236,r1"),
            ("8DED D0FE", "S.mov{11} #0xFFFFFFFE,a0"),
            ("CDEC 1000 3BFF", "S.mov{21} #0xFFFFF800,a0"),
            ("F3B4 6901 3801", "SC.mov{22} #0x1348,r1"),
            ("C9E9 0D0E 3A00", "M0.add{18} a14,#0x20000,a13"),
            ("F850 0814 B390 002B", "SC.adds{32} g3,#0x50081400,r1"),
            ("F8FF FFFF 8BE9 F4FC", "M1.add{32} a12,#0xFFFFFFFF,a4"),
        ]:
            with self.subTest(words=words):
                cells = [int(s, 16) for s in words.split()]
                self.assertEqual(encode(text), cells)
                self.assertEqual(decode([0x3CA0] + cells + [0x3007], 1), (text, len(cells)))
                listing = disassemble(image(assemble(text + "\nhalt")))
                self.assertIn(text, [line for _, _, line in listing])

    def test_short_alias(self):
        for src in range(8):
            for dst in range(8):
                for imm in range(8):
                    cells = [0xB390, imm << 10 | dst << 5 | src]
                    self.assertEqual(encode(decode(cells)[0]), cells)
        self.assertEqual(encode("SC.adds r0,#0,r0"), [0])
        self.assertEqual(decode([0xF3B4, 0x1001, 0x3007])[1], 2)

    def test_invalid(self):
        for text in ("SC.index{2} r8,r0,r1", "SC.adds{8} r0,#256,r1",
                     "S.mov{11} #1024,a1", "S.mov{11,u} #2048,a1",
                     "S.mov{11} #0x100000001,a1", "SC.mov{22} #0x100000000,r1",
                     "M0.add{18} a0,#262144,a1", "M0.add{18} a4294967296,#1,a1",
                     "M1.mpy{su} a16h,a2l,a0", "VA.vsqax{8op} vi5[0],vo0[0]"):
            with self.subTest(text=text), self.assertRaises(EncodeError):
                encode(text)
            sim = X({})
            sim.vreg["vi5"] = [0x00030004] * 16
            with self.subTest(text=text), self.assertRaisesRegex(XErr, "cannot encode"):
                sim.run([text])

    def test_arithmetic(self):
        for words, inputs, dst, expected in [
            ("B3C9 09A3", {"r3": 0x136AC587, "g5": 0xFFEF8321}, "r2", 0x26C50E2F),
            ("B3C8 B84E", {"g6": 0x136AC587, "r2": 0xFFEF8321}, "g6", 0x137B4266),
            ("B3CB 0342", {"r2": 2972202189, "s2": 4537}, "r0", 0xC4A0E4ED),
            ("C9E9 0D0E 3A00", {"a14": 0x126AC591}, "a13", 0x126CC591),
            ("CDEC 1000 3BFF", {}, "a0", 0xFFFFF800),
        ]:
            sim = X({})
            sim.r.update(inputs)
            sim.run([decode([int(s, 16) for s in words.split()])[0]])
            self.assertEqual(sim.r[dst], expected)

    def test_power(self):
        sim = X({})
        sim.vreg["vi9"] = [0x80008000, 0x00030004] * 8
        sim.vreg["vo0"] = [3, 0xFFFFFFF7] * 8
        op = "VA.vsqacx{8op} vi9[0],vo0[0]"
        sim.run([op])
        self.assertEqual(sim.vreg["vo0"], [0x80000003, 16] * 8)
        with self.assertRaises(XErr):
            X({}).run([op])


if __name__ == "__main__":
    unittest.main()
