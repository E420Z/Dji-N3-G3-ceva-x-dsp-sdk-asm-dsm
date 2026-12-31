"""Offline comparison with the pinned, filtered N3 data. See docs/N3.md."""
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cevax import decode, encode
from cevax.sim import X

DIGESTS = {
    "coverage-4314.csv": "fd67e715818e9b8d766cd4bc74bdf8ece3a8fcab83683f7f800a548663161c00",
    "hardware-screen.csv": "3ef64f17d08d31bd03ff5ee6b58711e4207312ae2b1a37ad7e1fb995e6762f1b",
    "product-samples.csv": "b394fc1aa7bceb73478733a1e981080aa3459ba3cf3dbafad9f91520fae3d986",
    "receiver-trials.jsonl": "7d735d45f33d5c05cdcb81e07e6d4d2cc8da25257bf8f025ded13b1f1ab7da6c",
}


def rows(root, name):
    data = (root / name).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != DIGESTS[name]:
        raise ValueError("Unexpected input version: " + name)
    lines = data.decode("utf-8").splitlines()
    return csv.DictReader(lines) if name.endswith(".csv") else map(json.loads, lines)


def classify(row):
    cells = [int(s, 16) for s in row["encoding"].split()]
    text, n = decode(cells)
    if text.startswith("."):
        return "raw", text
    if n != len(cells):
        return "partial", text
    return ("exact" if encode(text) == cells else "alternate"), text


def replay(row):
    status, text = classify(row)
    if status != "exact":
        raise ValueError((row["encoding"], status))
    args = text.split()[1].split(",")
    sim = X({})
    if "test" in row:
        src, dst = [a.split("[")[0] for a in args]
        sim.vreg[src] = row["x"].copy()
        if row["test"] == "energy_load":
            expected = row["energy_only"]  # Check the isolated control only.
        else:
            sim.vreg[dst] = row["old"].copy()
            expected = row["result"]
        sim.run([text])
        actual = sim.vreg[dst]
        if sim.vreg[src] != row["x"]:
            raise ValueError("source changed: " + text)
    else:
        dst = args[-1]
        product = "measured" in row
        if product and row["initial"]:
            sim.r[dst] = int(row["initial"], 16)
        for operand, field in zip(args[:-1], ("x", "y")):
            if not operand.startswith("#"):
                sim.r[operand.rstrip("lh")] = int(row[field], 16 if product else 10)
        expected = int(row["measured" if product else "low_word"], 16)
        sim.run([text])
        actual = sim.r[dst]
    if actual != expected:
        raise ValueError((row["encoding"], text, actual, expected))


def main(root):
    counts = Counter()
    for row in rows(root, "coverage-4314.csv"):
        counts[row["scope"], classify(row)[0]] += 1
    for key in sorted(counts):
        print(*key, counts[key])
    exact = sum(n for (_, state), n in counts.items() if state == "exact")
    print("Exact:", exact, "of", sum(counts.values()))
    if any(counts[scope, "exact"] < minimum for scope, minimum in
           (("standalone", 2863), ("isolated member", 876), ("packet only", 152))):
        raise ValueError("N3 round-trip regression")
    checked = Counter()
    for name in ("hardware-screen.csv", "product-samples.csv", "receiver-trials.jsonl"):
        for row in rows(root, name):
            if row.get("panel") in ("stepbank", "stepio"):
                continue
            if "test" in row and row["test"] not in ("energy", "accumulate", "energy_load"):
                continue
            replay(row)
            checked[name] += 1
    if tuple(checked.values()) != (698, 285, 72):
        raise ValueError("Missing output records: %s" % checked)
    print("Matching output records:", dict(checked))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python tests/check_n3.py /path/to/findings/n3")
    main(Path(sys.argv[1]))
