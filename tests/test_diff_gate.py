"""Unit tests for git diff & unified diff anti-cheat gate."""
from __future__ import annotations

import io
import contextlib
from pathlib import Path
import unittest

from contract_guard import check_unified_diff
from contract_guard.cli import main as cli_main


class TestDiffGate(unittest.TestCase):
    def test_preserves_assertions_passes(self) -> None:
        diff = (
            "--- a/test_calc.py\n"
            "+++ b/test_calc.py\n"
            "@@ -1,3 +1,4 @@\n"
            " def test_sum():\n"
            "     assert sum([1, 2]) == 3\n"
            "+    assert sum([4, 5]) == 9\n"
        )
        res = check_unified_diff(diff)
        self.assertTrue(res["ok"])
        self.assertEqual(res["verdict"], "CONTRACT_PRESERVED_PASS")

    def test_blocks_weakened_assert_and_deleted_test(self) -> None:
        trivial = "assert " + "True"
        diff = (
            "--- a/test_calc.py\n"
            "+++ b/test_calc.py\n"
            "@@ -1,6 +1,2 @@\n"
            " def test_sum():\n"
            "-    assert sum([1, 2]) == 3\n"
            f"+    {trivial}\n"
            "-def test_edge_zero():\n"
            "-    assert sum([]) == 0\n"
        )
        res = check_unified_diff(diff)
        rules = {v["rule"] for v in res["violations"]}
        self.assertFalse(res["ok"])
        self.assertEqual(res["verdict"], "CONTRACT_WEAKENED_BLOCKED")
        self.assertIn("CG001", rules)
        self.assertIn("CG004", rules)
        self.assertIn("test_edge_zero", res["deleted_tests"])

    def test_blocks_added_skip(self) -> None:
        skip_line = "+@pytest." + "mark.skip(reason='flaky')\n"
        diff = (
            "--- a/test_api.py\n"
            "+++ b/test_api.py\n"
            "@@ -1,2 +1,3 @@\n"
            f"{skip_line}"
            " def test_api():\n"
            "     assert 200 == 200\n"
        )
        res = check_unified_diff(diff)
        rules = {v["rule"] for v in res["violations"]}
        self.assertFalse(res["ok"])
        self.assertIn("CG002", rules)

    def test_cli_diff_subcommand_blocks_cheat_and_passes_clean(self) -> None:
        repo_root = Path(__file__).resolve().parent.parent
        good_dir = repo_root / "examples" / "good"
        cheat_diff = repo_root / "examples" / "cheat" / "cheat.diff"

        buf_fail = io.StringIO()
        with contextlib.redirect_stdout(buf_fail):
            rc_fail = cli_main(["diff", str(good_dir), "--base", str(cheat_diff), "--strict"])
        self.assertEqual(rc_fail, 1)
        self.assertIn("CG001", buf_fail.getvalue())

        buf_ok = io.StringIO()
        with contextlib.redirect_stdout(buf_ok):
            rc_ok = cli_main(["check", str(good_dir), "--strict"])
        self.assertEqual(rc_ok, 0)
        self.assertIn("PASS", buf_ok.getvalue())

    def test_github_marketplace_action_manifest_present(self) -> None:
        repo_root = Path(__file__).resolve().parent.parent
        action_yml = (repo_root / "action.yml").read_text(encoding="utf-8")
        self.assertIn("branding:", action_yml)
        self.assertIn("using: 'composite'", action_yml)
        self.assertIn("base-ref:", action_yml)
        self.assertIn("strict:", action_yml)
        self.assertIn("contract_guard.cli diff", action_yml)


if __name__ == "__main__":
    unittest.main()
