"""Run from the bindiff-ng v8.2.0 checkout with its Python wheel installed.

    python bindiff-one-jump.py

The bundled .BinExport files are sufficient. No IDA installation is needed.
"""

import json
from pathlib import Path
import subprocess
import sys
import tempfile

import bindiff


def compare(weight, report=None):
    root = Path("fixtures/insider")
    primary = root / "insider_gcc.BinExport"
    secondary = root / "insider_lcc.BinExport"
    steps = bindiff.get_default_config()["function_matching"]
    step = next(s for s in steps if s["name"] == "function: address sequence")
    if weight == "extra-step":
        assert steps[-1]["name"] == "function: call graph neighbour assignment"
        steps.insert(-1, {"name": "function: call sequence matching(sequence)",
                          "confidence": 0})
    elif weight == "off":
        steps.remove(step)
    else:
        step["confidence"] = float(weight)
    bindiff.set_config({"function_matching": steps})

    with tempfile.TemporaryDirectory() as tmp:
        result = str(Path(tmp) / "pair.BinDiff")
        status = bindiff.diff(str(primary), str(secondary), result)
        if status:
            raise RuntimeError(f"bindiff.diff failed with code {status}")
        with bindiff.BinDiffDatabase.open(result) as db:
            matches = {(m.address_primary, m.address_secondary): m for m in db}

    truth = root / "insider_gcc_vs_insider_lcc.truth"
    known = {tuple(int(n, 16) for n in line.split()[:2])
             for line in truth.read_text().splitlines() if line.strip()}
    if report:
        rows = [[i, j, m.name_primary, m.name_secondary, m.algorithm]
                for (i, j), m in matches.items()]
        Path(report).write_text(json.dumps(rows))
    pair = matches.get((0x405C20, 0x404B6C))
    print(weight, len(matches), len(known & matches.keys()), end=" ")
    if pair:
        print(pair.name_primary, pair.name_secondary,
              f"{pair.similarity:.2f}", f"{pair.confidence:.6f}", pair.basic_blocks)
    else:
        print("pair absent")


def changes(tmp):
    def read(setting):
        rows = json.loads((tmp / setting).read_text())
        return {(i, j): info for i, j, *info in rows}

    baseline, extra = read("0.4"), read("extra-step")
    truth = Path("fixtures/insider/insider_gcc_vs_insider_lcc.truth")
    known = {tuple(int(n, 16) for n in line.split()[:2])
             for line in truth.read_text().splitlines() if line.strip()}
    for i, j in sorted(extra.keys() ^ baseline.keys()):
        key = i, j
        change = "+" if key in extra else "-"
        grade = "unlisted"
        if key in known:
            grade = "known"
        elif any(i == a or j == b for a, b in known):
            grade = "conflict"
        print(change, f"{i:08X}", f"{j:08X}", grade, *(extra if key in extra else baseline)[key])


if __name__ == "__main__":
    if len(sys.argv) > 1:
        compare(*sys.argv[1:])
    else:
        # Each process constructs its matching steps with fresh weights.
        print("setting pairs known primary secondary similarity confidence blocks",
              flush=True)
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            for setting in [f"{i / 10:.1f}" for i in range(11)] + ["off", "extra-step"]:
                args = [sys.executable, __file__, setting]
                if setting in ("0.4", "extra-step"):
                    args.append(str(tmp / setting))
                subprocess.run(args, check=True)
            changes(tmp)
