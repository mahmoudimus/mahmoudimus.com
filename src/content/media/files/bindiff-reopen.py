"""Run from the v8.5.1 checkout with the bindiff-ng 8.5.1 wheel installed.

Uses a temporary result. No IDB is opened and no symbols are written to IDA.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import bindiff
from ida_plugin import controller
from ida_plugin.session import DiffSession


def reopen(path):
    session = DiffSession(controller.BinDiffController())
    session.open_result(path)
    pairs = {m.id: (m.address_primary, m.address_secondary)
             for m in session.controller.database}
    return session, pairs


def main():
    primary = "fixtures/insider/insider_gcc.BinExport"
    secondary = "fixtures/insider/insider_lcc.BinExport"
    with TemporaryDirectory() as tmp:
        path = str(Path(tmp) / "test.BinDiff")
        status = bindiff.diff(primary, secondary, path)
        if status != 0:
            raise RuntimeError(f"diff returned {status}")
        session, original = reopen(path)
        session.save()
        session.close_result()

        session, saved = reopen(path)
        assert saved == original
        session.controller.set_binexports(primary, secondary)
        with patch.object(controller, "_portable_comments",
                          wraps=controller._portable_comments) as reader:
            for match_id in saved:
                session.controller.plan_comment_ports([match_id])
            print(f"{len(saved)} plans, {reader.call_count} comment read")
            assert reader.call_count == 1

        selected = sorted(saved)[:3]
        session.set_selection(selected)
        removed = session.unmatch(selected)
        assert removed == 3 and not session.selected_ids
        session.save()
        session.close_result()

        session, kept = reopen(path)
        assert kept == {k: v for k, v in saved.items() if k not in selected}
        print(f"{len(original)} original, {len(saved)} reopened, {len(kept)} remaining")
        session.close_result()


if __name__ == "__main__":
    main()
