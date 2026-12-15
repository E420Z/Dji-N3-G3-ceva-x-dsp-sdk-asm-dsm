"""cevasm.py - assembler for the DSP in DJI N3 goggles (CEVA-X family core in the S2 radio chip).

usage:  python cevasm.py SOURCE.s [-o OUT.bin] [--hex] [--list] [--layout line|pack] [--base ADDR]
        python cevasm.py -e "SC.mov #0x63100,r0; LS0.st{dw} a1,(r0)+"

  -o OUT.bin       write the image: 16-bit cells, little-endian, in memory order from offset 0
  --hex            print the image as hex cells (memory order)
  --list           print a listing: logical address, cells (execution order), source text
  --layout         line (default): one instruction per 16-byte line; pack: instructions back to back
  --base ADDR      program-memory address of the image's first byte (used for absolute branches / calls); default 0
Source syntax: docs/ASSEMBLER.md. Exit code 1 on an error or a hardware-loop rule violation (docs/PITFALLS.md)."""
import argparse, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cevax

def main():
    ap = argparse.ArgumentParser(description="assembler for the N3 DSP")
    ap.add_argument("source", nargs="?"); ap.add_argument("-e", help="source text, ';' between instructions")
    ap.add_argument("-o"); ap.add_argument("--hex", action="store_true"); ap.add_argument("--list", action="store_true")
    ap.add_argument("--layout", default="line", choices=["line", "pack"]); ap.add_argument("--base", default="0")
    ap.add_argument("--allow-loop-tail", action="store_true", help="accept instructions in a loop's two tail packets")
    a = ap.parse_args()
    if not a.source and not a.e: ap.error("give SOURCE.s or -e")
    src = a.e.replace(";", "\n") if a.e else open(a.source, encoding="utf-8").read()
    try:
        prog = cevax.assemble(src, a.layout, base=int(a.base, 0))
    except cevax.EncodeError as e:
        print("error: %s" % e, file=sys.stderr); return 1
    if prog.loop_problems and not a.allow_loop_tail:
        print("\n".join("loop rule: " + p for p in prog.loop_problems), file=sys.stderr); return 1
    img = cevax.image(prog)
    if a.list:
        for addr, cs, txt in prog.listing:
            print("%08X  %-20s %s" % (int(a.base, 0) + addr, " ".join("%04X" % c for c in cs), txt))
    if a.hex: print(" ".join("%04X" % c for c in img))
    if a.o:
        open(a.o, "wb").write(struct.pack("<%dH" % len(img), *img))
        print("%s: %d bytes" % (a.o, 2 * len(img)), file=sys.stderr)
    if not (a.list or a.hex or a.o): print(" ".join("%04X" % c for c in img))
    return 0

if __name__ == "__main__":
    sys.exit(main())
