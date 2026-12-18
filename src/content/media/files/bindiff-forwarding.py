"""Run from the bindiff-ng root with the subgroup forwarding extension. CSV goes to stdout.

Set JOBS=1 for serial measurements. Elapsed milliseconds include process
startup and database writes. Matcher times are exclusive engine measurements.
Each invocation starts a fresh interpreter, including repeats.
"""
import csv
import hashlib
import itertools
import os
import sqlite3
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path("fixtures").resolve()
SIM = "function: code similarity"
ADDR = "function: address sequence"
FORWARD = "function: subgroup forwarding"
MODES = ("Default", "Before", "SimilarityOnly", "ForwardOnly")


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


def worker(a, b, output, mode, names, sequence):
    import bindiff
    from bindiff.matching import preset_config, validate_config

    config = preset_config("Default")
    steps = config["function_matching"]
    index = next(i for i, s in enumerate(steps) if s["name"] == ADDR)
    if mode == "ForwardOnly":
        steps.insert(index, {"name": FORWARD, "confidence": 0.0})
    elif mode in ("Before", "SimilarityOnly"):
        extra = preset_config("Experimental")["function_matching"]
        step = next(s for s in extra if s["name"] == SIM)
        if mode == "SimilarityOnly":
            step["forward_subgroups"] = False
        steps.insert(index, step)
    if names == "0":
        steps[:] = [s for s in steps if s["name"] != "function: name hash matching"]
    if sequence == "1":
        assert steps[-1]["name"] == "function: call graph neighbour assignment"
        steps.insert(-1, dict(name="function: call sequence matching(sequence)", confidence=0))
    validate_config(config)
    bindiff.set_config(config)
    sys.exit(bindiff.diff(a, b, output))


def measure(job):
    fixture, a, b, truth, names, sequence, run = job
    known = {x for x, y in truth}
    rows = []
    for mode in MODES:
        row = dict(fixture=fixture, names=names, call_sequence=sequence, run=run, mode=mode)
        with TemporaryDirectory() as tmp:
            output = Path(tmp) / "out.BinDiff"
            start = time.perf_counter()
            proc = subprocess.run([sys.executable, __file__, a, b, output, mode,
                                   str(names), str(sequence)], capture_output=True, text=True)
            row["elapsed_ms"] = round((time.perf_counter() - start) * 1000, 3)
            if proc.returncode:
                error = (proc.stderr or proc.stdout).strip()
                if fixture != "self":
                    raise RuntimeError(error)
                row["error"] = f"exit {proc.returncode} {error[-180:]}".rstrip()
                rows.append(row)
                continue
            with sqlite3.connect(output) as db:
                pairs = set(db.execute("SELECT address1,address2 FROM function"))
                stats = {name: (calls, ns / 1e6, count) for name, calls, ns, count in db.execute(
                    "SELECT name,invocations,elapsed_ns,downstream_matches FROM algorithm_runtime")}
                credit = dict(db.execute("SELECT a.name, COUNT(*) FROM function f "
                                         "JOIN functionalgorithm a ON f.algorithm=a.id GROUP BY a.name"))
            db.close()
        if mode == "Default":
            base = pairs
        digest = hashlib.sha256("".join(f"{x:x} {y:x}\n" for x, y in sorted(pairs)).encode())
        row.update(pairs=len(pairs), removed=len(base - pairs), added=len(pairs - base),
                   pair_sha256=digest.hexdigest())
        if truth:
            row.update(truth=len(truth), correct=len(pairs & truth),
                       wrong_primary=sum(x in known for x, y in pairs - truth))
        for name, prefix in [(SIM, "similarity"), (ADDR, "address"), (FORWARD, "forward")]:
            row[prefix + "_credit"] = credit.get(name, 0)
            calls, ms, downstream = stats.get(name, (None, None, None))
            row[prefix + "_calls"] = calls
            row[prefix + "_ms"] = ms
            row[prefix + "_downstream"] = downstream
        rows.append(row)
    return rows


def main():
    jobs = [(name, a, b, truth, names, sequence, run)
            for name, a, b, truth in cases()
            for names in ([1, 0] if truth else [1])
            for sequence in (0, 1)
            for run in range(1, 11 if truth else 3)]
    fields = ("fixture names call_sequence run mode pairs truth correct wrong_primary "
              "removed added similarity_credit similarity_calls similarity_ms "
              "similarity_downstream forward_credit forward_calls forward_ms forward_downstream "
              "address_credit address_calls address_ms address_downstream elapsed_ms pair_sha256 error").split()
    writer = csv.DictWriter(sys.stdout, fields, lineterminator="\n")
    writer.writeheader()
    with ThreadPoolExecutor(max_workers=int(os.getenv("JOBS", "4"))) as pool:
        for rows in pool.map(measure, jobs):
            writer.writerows(rows)
            sys.stdout.flush()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        worker(*sys.argv[1:])
    main()
