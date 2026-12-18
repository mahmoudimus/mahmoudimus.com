"""Run python bindiff-offsets.py ./patched-bindiff from the BinDiff-NG checkout.

The 8.2.0 Python wheel supplies the protobuf definitions. The patched CLI
does the matching. All changes are to temporary copies of the exports.
"""

from pathlib import Path
import json
import sqlite3
import subprocess
import sys
import tempfile

from bindiff._pb.binexport2_pb2 import BinExport2


def rewrite(source, dest, replacements):
    export = BinExport2.FromString(source.read_bytes())
    counts = {}
    for graph in export.flow_graph:
        block = export.basic_block[graph.entry_basic_block_index]
        addr = export.instruction[block.instruction_index[0].begin_index].address
        if addr not in replacements:
            continue
        old, new = replacements[addr]
        count = 0
        for index in graph.basic_block_index:
            for span in export.basic_block[index].instruction_index:
                for pos in range(span.begin_index, span.end_index or span.begin_index + 1):
                    ins = export.instruction[pos]
                    for slot, op in enumerate(ins.operand_index):
                        operand = export.operand[op]
                        if len(operand.expression_index) < 4:
                            continue
                        ids = operand.expression_index
                        expr = export.expression[ids[-1]]
                        if (export.expression[ids[-4]].type != BinExport2.Expression.DEREFERENCE
                                or expr.immediate != old):
                            continue
                        # The export interns operands and expressions. Editing
                        # either in place would also change unrelated functions.
                        copy = export.operand.add()
                        copy.CopyFrom(operand)
                        replacement = export.expression.add()
                        replacement.CopyFrom(expr)
                        replacement.immediate = new
                        copy.expression_index[-1] = len(export.expression) - 1
                        ins.operand_index[slot] = len(export.operand) - 1
                        count += 1
        counts[addr] = count
    assert counts == {a: 3 for a in replacements}, counts
    dest.write_bytes(export.SerializeToString())


def run(binary, root, label, first, second):
    primary, secondary = sorted(Path("fixtures/libssl").glob("*.BinExport"), reverse=True)
    out = root / label
    out.mkdir()
    rewrite(primary, out / "a.BinExport", dict(zip((0x30cd0, 0x319b0),
                                                  zip((0xa0, 0xec), first))))
    rewrite(secondary, out / "b.BinExport", dict(zip((0x2e060, 0x2e100),
                                                    zip((0xec, 0xa0), second))))
    subprocess.run([binary, "--nologo", f"--config={root / 'settings.json'}",
                    f"--primary={out / 'a.BinExport'}", f"--secondary={out / 'b.BinExport'}",
                    f"--output_dir={out}", "--output_format=bin"],
                   check=True, stdout=subprocess.DEVNULL)
    database, = out.glob("*.BinDiff")
    db = sqlite3.connect(str(database))
    try:
        matches = dict(db.execute("SELECT address1,address2 FROM function"))
    finally:
        db.close()
    print(label, hex(matches[0x30cd0]), hex(matches[0x319b0]))


if __name__ == "__main__":
    config = json.loads(Path("bindiff.json").read_text())
    config["function_matching"] = [
        s for s in config["function_matching"] if "name hash" not in s["name"]
    ]
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        (root / "settings.json").write_text(json.dumps(config))
        binary = Path(sys.argv[1]).resolve()
        run(binary, root, "original", (0xa0, 0xec), (0xec, 0xa0))
        run(binary, root, "new-values", (0x30, 0x58), (0x58, 0x30))
        run(binary, root, "swapped", (0x30, 0x58), (0x30, 0x58))
        run(binary, root, "duplicate", (0x30, 0x58), (0x30, 0x30))
        run(binary, root, "missing", (0x30, 0x58), (0x58, 0))
