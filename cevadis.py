"""cevadis.py - disassembler for the DSP in DJI N3 goggles (CEVA-X family core in the S2 radio chip).

usage:  python cevadis.py IMAGE.bin [--base ADDR] [--start OFF] [--length N] [--all]
        python cevadis.py --hex "3CA0 3CA0 ..."          (cells in memory order)

The image is 16-bit little-endian cells in memory order; --start must be a multiple of 16 (whole lines).
Output: logical (execution-order) address, cells in execution order, text. Cells it does not know print as
'.cells XXXX'. NOP-only rows are hidden unless --all."""
import argparse, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cevax

def main():
    ap = argparse.ArgumentParser(description="disassembler for the N3 DSP")
    ap.add_argument("image", nargs="?"); ap.add_argument("--hex"); ap.add_argument("--base", default="0")
    ap.add_argument("--start", default="0"); ap.add_argument("--length", default=None); ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    if a.hex: cells = [int(x, 16) for x in a.hex.split()]
    elif a.image:
        b = open(a.image, "rb").read(); cells = list(struct.unpack("<%dH" % (len(b) // 2), b[:len(b) // 2 * 2]))
    else: ap.error("give IMAGE.bin or --hex")
    start = int(a.start, 0)
    if start % 16: ap.error("--start must be a multiple of 16")
    cells = cells[start // 2:]
    if a.length: cells = cells[:int(a.length, 0) // 2]
    for addr, cs, txt in cevax.disassemble(cells, base=int(a.base, 0) + start, show_nops=a.all):
        print("%08X  %-20s %s" % (addr, " ".join("%04X" % c for c in cs), txt))
    return 0

if __name__ == "__main__":
    sys.exit(main())
