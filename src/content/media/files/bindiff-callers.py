"""From the BinDiff-NG checkout, run python bindiff-callers.py OLD_CLI NEW_CLI.

OLD_CLI is a copy of the 8.2.0 executable. NEW_CLI has the caller fix.
Uses the checkout's bindiff.json for both. No IDA or Python wheel required.
"""
import argparse
import csv
import itertools
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time

ROOT = Path("fixtures").resolve()


def cases():
    for name in ("insider", "libssl", "minievil", "mydoom"):
        folder = ROOT / name
        a, b = sorted(folder.glob("*.BinExport"), reverse=name in ("libssl", "mydoom"))
        truth, = folder.glob("*.truth")
        pairs = {tuple(int(s, 16) for s in line.split()[:2])
                 for line in truth.read_text().splitlines() if line.strip()}
        yield name, a, b, pairs
    a, = (ROOT / "self-diff").glob("*.BinExport")
    yield "self", a, a, set()
    a = ROOT / "insider/insider_gcc.BinExport"
    yield "self-gcc", a, a, set()
    for a, b in itertools.combinations(sorted((ROOT / "benchmark").glob("*.BinExport")), 2):
        yield a.stem[:5] + "-" + b.stem[:5], a, b, set()


def compare(binary, a, b, config):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        if a == b:
            b = path / "copy.BinExport"
            shutil.copyfile(a, b)
        cfg = path / "config.json"
        cfg.write_text(json.dumps(config))
        start = time.monotonic()
        subprocess.run([str(binary), "--nologo", f"--config={cfg}",
                        f"--primary={a}", f"--secondary={b}",
                        "--output_format=bin", f"--output_dir={path}"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, check=True)
        elapsed = time.monotonic() - start
        database, = path.glob("*.BinDiff")
        db = sqlite3.connect(str(database))
        try:
            return set(db.execute("SELECT address1,address2 FROM function")), elapsed
        finally:
            db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old", type=Path)
    parser.add_argument("new", type=Path)
    args = parser.parse_args()
    out = csv.writer(sys.stdout)
    out.writerow(["fixture", "names", "sequence", "build", "pairs", "truth",
                  "correct", "conflicts", "wrong_primary", "removed", "added", "seconds"])
    for name, a, b, truth in cases():
        left = {i for i, j in truth}
        right = {j for i, j in truth}
        for names in ([True, False] if truth else [True]):
            for sequence in (False, True):
                cfg = json.loads(Path("bindiff.json").read_text())
                steps = cfg["function_matching"]
                if not names:
                    steps[:] = [s for s in steps if "name hash" not in s["name"]]
                if sequence:
                    assert steps[-1]["name"] == "function: call graph neighbour assignment"
                    steps.insert(-1, dict(name="function: call sequence matching(sequence)",
                                          confidence=0))
                for build, binary in (("old", args.old), ("new", args.new)):
                    try:
                        pairs, elapsed = compare(binary.resolve(), a, b, cfg)
                    except subprocess.CalledProcessError as error:
                        if name != "self" or "parsing failed" not in error.stderr:
                            print(error.stderr, file=sys.stderr)
                            raise
                        print(build, error.stderr.strip(), file=sys.stderr)
                        continue
                    if build == "old":
                        baseline = pairs
                    conflicts = sum(i in left or j in right for i, j in pairs - truth)
                    wrong = sum(i in left for i, j in pairs - truth)
                    if a == b:
                        conflicts = sum(i != j for i, j in pairs)
                    out.writerow([name, int(names), int(sequence), build, len(pairs),
                                  len(truth), len(pairs & truth), conflicts, wrong,
                                  len(baseline - pairs), len(pairs - baseline),
                                  round(elapsed, 3)])
                    sys.stdout.flush()


if __name__ == "__main__":
    main()
