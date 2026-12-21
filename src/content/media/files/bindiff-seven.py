"""Run with bindiff-ng 8.7.0 from the root of the bindiff-ng checkout."""
from pathlib import Path
from tempfile import TemporaryDirectory

import bindiff
from bindiff.binexport import read_function_details

root = Path("fixtures/benchmark")
left, right = [next(root.glob(prefix + "*.BinExport")) for prefix in ("730ba8", "739a40")]
with TemporaryDirectory() as folder:
    output = str(Path(folder) / "seven.BinDiff")
    if bindiff.diff(str(left), str(right), output) != 0:
        raise RuntimeError("Comparison failed")
    with bindiff.BinDiffDatabase.open(output) as db:
        pair = db.find_match(primary=0x140007070)
        evidence = db.match_details(pair.id)
        assert evidence["provenance"]["candidates_truncated"] == "false"
        score = float(dict(evidence["facts"])["score:" + pair.algorithm])
        # The inspector also shows candidates competing for the right-hand address.
        rivals = [(int(b, 16), s) for a, b, step, s, reason in evidence["candidates"]
                  if int(a, 16) == pair.address_primary and step == pair.algorithm]
        print(len(rivals), "rejected partners")
        runner_up = max(rivals, key=lambda item: item[1])
        size = read_function_details(str(left))[pair.address_primary].instructions
        sizes = read_function_details(str(right))
        for address, weight in [(pair.address_secondary, score), runner_up]:
            other = sizes[address].instructions
            votes = int(weight)
            assert abs(weight - (votes + 0.5 * min(size, other) / max(size, other))) < 1e-9
            print(f"{address:#x}  {votes} + 0.5 * {min(size, other)}/{max(size, other)} = {weight:.4f}")
