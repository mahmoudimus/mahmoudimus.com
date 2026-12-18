"""Run from the bindiff-ng repository root with the 8.4.0 wheel installed."""

from pathlib import Path
from tempfile import TemporaryDirectory

from bindiff import BinDiffDatabase
from bindiff.headless import run_headless
from bindiff.matching import preset_config, validate_config
from ida_plugin.diff_runner import worker_arguments

root = Path("fixtures/mydoom")
primary = root / "Mydoom-vc_orig.BinExport"
secondary = root / "Mydoom-vc_optz.BinExport"
truth = root / "Mydoom-vc_orig_vs_Mydoom-vc_optz.truth"
known = {tuple(int(x, 16) for x in line.split()[:2])
         for line in truth.read_text().splitlines() if line.strip()}
similarity = "function: code similarity"
sequence = "function: address sequence"


def insert_similarity(offset):
    config = preset_config("Default")
    steps = config["function_matching"]
    extra = preset_config("Experimental")["function_matching"]
    step = next(s for s in extra if s["name"] == similarity)
    index = next(i for i, s in enumerate(steps) if s["name"] == sequence)
    steps.insert(index + offset, step)
    return config


def compare(label, config, output):
    validate_config(config)
    args = worker_arguments(primary, secondary, output, matching_config=config)
    result = run_headless(args, timeout=3600)
    if not result.ok:
        raise RuntimeError(result.message)
    with BinDiffDatabase.open(str(output)) as db:
        pairs = {(m.address_primary, m.address_secondary) for m in db}
        match = db.find_match(primary=0x401cf0)
        stats = db.algorithm_statistics()
        print(label, len(pairs), len(pairs & known), hex(match.address_secondary),
              match.algorithm, stats[sequence]["calls"], stats.get(similarity))
        return pairs


with TemporaryDirectory() as directory:
    results = {}
    for label, cfg in [("Default", preset_config("Default")),
                       ("Experimental", preset_config("Experimental")),
                       ("Before", insert_similarity(0)),
                       ("After", insert_similarity(1))]:
        results[label] = compare(label, cfg, Path(directory) / f"{label}.BinDiff")
    print("Before equals Experimental", results["Before"] == results["Experimental"])
    print("After equals Default", results["After"] == results["Default"])
    for label, other in [("Default", "Experimental"), ("Experimental", "Default")]:
        for a, b in sorted(results[label] - results[other]):
            print(label, hex(a), hex(b), "in truth file", (a, b) in known)
