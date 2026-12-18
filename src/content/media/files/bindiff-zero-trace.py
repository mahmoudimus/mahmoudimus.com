"""Run from the v8.4.0 root with a CLI built with bindiff-zero-trace.patch.

python3 bindiff-zero-trace.py path/to/bindiff
"""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory


def run(label, offset=None, omit=0):
    cfg = json.loads(Path("bindiff.json").read_text())
    steps = cfg["function_matching"]
    if offset is not None:
        index = next(i for i, s in enumerate(steps)
                     if s["name"] == "function: address sequence")
        steps.insert(index + offset, {"name": "function: code similarity",
                                      "confidence": 0.6})
    print(label, flush=True)
    with TemporaryDirectory() as tmp:
        path = Path(tmp)
        config = path / "config.json"
        config.write_text(json.dumps(cfg))
        subprocess.run([sys.argv[1], "--nologo", f"--config={config}",
                        "--primary=fixtures/mydoom/Mydoom-vc_orig.BinExport",
                        "--secondary=fixtures/mydoom/Mydoom-vc_optz.BinExport",
                        "--output_format=bin", f"--output_dir={path}"],
                       env=dict(os.environ, BINDIFF_OMIT_FORWARD=str(omit)),
                       stdout=subprocess.DEVNULL, check=True)
        db = sqlite3.connect(next(path.glob("*.BinDiff")))
        try:
            pairs = dict(db.execute("SELECT address1, address2 FROM function"))
        finally:
            db.close()
    print(len(pairs), "pairs; 0x401cf0 ->", hex(pairs[0x401cf0]), flush=True)
    return pairs


default = run("Default")
before = run("Before", 0)
after = run("After", 1)
skip19 = run("Before, skip #19", 0, 19)
skip20 = run("Before, skip #20", 0, 20)
assert before == skip19
assert default == after == skip20
assert before.items() - default.items() == {(0x401cf0, 0x406d70)}
assert default.items() - before.items() == {(0x401cf0, 0x404db0)}
