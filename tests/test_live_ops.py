"""Tests for tools/cvlive/ops.py on FakeDatabase and a temporary Workspace."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
sys.path.insert(0, str(HERE))

from cvlive import ops  # noqa: E402
from cvlive.workspace import Workspace  # noqa: E402
from live_fake import FakeDatabase, make_row, code_sha  # noqa: E402

GOOD = "For Each LU Part\r\n  COMMENT = 'x'\r\n\r\n"
GOOD_LF = "For Each LU Part\n  COMMENT = 'x'\n\n"
BAD = "For Each LU Part\r\n  If COMMENT = 'x'\r\n"
ORIG_CODE = "For Each LU Part\r\n  COMMENT = 'orig'\r\n\r\n"
HEB = "שלום"


def make_db(**kw):
    rows = [
        make_row(1, 1, "First", "; one\r\n"),
        make_row(2, 2, "Alpha", ORIG_CODE),
        make_row(3, 3, "Divider", "", type_id=4, type="Divider"),
        make_row(4, 4, "Last", "; four\r\n", disabled=True),
    ]
    return FakeDatabase(rows)


class OpsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ws = Workspace(root=Path(self.tmp.name) / "ws")
        self.db = make_db()

    def backups(self):
        return list(self.ws.backup_dir.glob("*.json")) if self.ws.backup_dir.exists() else []


class ForkTest(OpsTest):
    def test_fork_keeps_original_code_and_places_copy_after(self):
        r = ops.cmd_fork(self.ws, self.db, 2)
        self.assertTrue(r["ok"])
        json.dumps(r)
        orig = self.db.get_script(2)
        copy = self.db.get_script(r["copy_id"])
        self.assertEqual(orig["code"], ORIG_CODE)
        self.assertEqual(copy["code"], ORIG_CODE)
        self.assertEqual(copy["ordinal"], orig["ordinal"] + 1)
        self.assertEqual(copy["name"], "Alpha (kit)")
        self.assertIn("next_step", r)
        self.assertIn("User Created Standards", r["next_step"])
        self.assertTrue(os.path.exists(r["backup"]))
        # later rows shifted
        self.assertEqual(self.db.get_script(3)["ordinal"], 4)
        self.assertEqual(self.db.get_script(4)["ordinal"], 5)
        ords = sorted(x["ordinal"] for x in self.db.rows)
        self.assertEqual(ords, [1, 2, 3, 4, 5])

    def test_original_disabled_copy_inherits_state(self):
        r = ops.cmd_fork(self.ws, self.db, 2)
        self.assertTrue(self.db.get_script(2)["disabled"])
        self.assertFalse(self.db.get_script(r["copy_id"])["disabled"])
        e = self.ws.created(r["copy_id"])
        self.assertEqual(e["kind"], "copy")
        self.assertEqual(e["of"], 2)
        self.assertEqual(e["original_disabled"], False)
        self.assertEqual(e["status"], "on")

    def test_fork_of_disabled_original_copy_is_disabled(self):
        r = ops.cmd_fork(self.ws, self.db, 4)
        self.assertTrue(self.db.get_script(r["copy_id"])["disabled"])
        self.assertTrue(r["original_disabled"])
        self.assertTrue(self.ws.created(r["copy_id"])["original_disabled"])

    def test_refusals(self):
        with self.assertRaises(ops.Refused):
            ops.cmd_fork(self.ws, self.db, 3)       # divider
        with self.assertRaises(ops.Refused):
            ops.cmd_fork(self.ws, self.db, 99)      # missing
        r = ops.cmd_fork(self.ws, self.db, 2)
        with self.assertRaises(ops.Refused):
            ops.cmd_fork(self.ws, self.db, r["copy_id"])   # tool-made row

    def test_second_fork_refused_while_copy_live_names_copy(self):
        r = ops.cmd_fork(self.ws, self.db, 2)
        with self.assertRaises(ops.Refused) as cm:
            ops.cmd_fork(self.ws, self.db, 2)
        self.assertIn(str(r["copy_id"]), str(cm.exception))

    def test_fork_allowed_after_restore_or_gone(self):
        r = ops.cmd_fork(self.ws, self.db, 2)
        ops.cmd_restore(self.ws, self.db, 2)
        r2 = ops.cmd_fork(self.ws, self.db, 2)
        self.assertNotEqual(r["copy_id"], r2["copy_id"])
        self.assertEqual(r2["copy_name"], "Alpha (kit 2)")
        # copy vanishes from the database
        self.db.rows = [x for x in self.db.rows if x["id"] != r2["copy_id"]]
        self.db.get_script(2)["disabled"] = False
        r3 = ops.cmd_fork(self.ws, self.db, 2)
        self.assertEqual(r3["copy_name"], "Alpha (kit 2)")

    def test_name_rules(self):
        r = ops.cmd_fork(self.ws, self.db, 2, name="My copy " + HEB)
        self.assertEqual(r["copy_name"], "My copy " + HEB)
        long_name = "N" * 61
        self.db.rows.append(make_row(10, 10, long_name, GOOD))
        r = ops.cmd_fork(self.ws, self.db, 10)
        self.assertEqual(len(r["copy_name"]), 61)
        self.assertTrue(r["copy_name"].endswith(" (kit)"))
        self.assertTrue(r["copy_name"].startswith("N" * 55))
        ops.cmd_restore(self.ws, self.db, 10)
        r = ops.cmd_fork(self.ws, self.db, 10)
        self.assertEqual(len(r["copy_name"]), 61)
        self.assertTrue(r["copy_name"].endswith(" (kit 2)"))
        ops.cmd_restore(self.ws, self.db, 10)
        r = ops.cmd_fork(self.ws, self.db, 10)
        self.assertTrue(r["copy_name"].endswith(" (kit 3)"))
        names = [x["name"] for x in self.db.rows]
        self.assertEqual(len(names), len(set(names)))

    def test_explicit_name_clash_refused(self):
        with self.assertRaises(ops.Refused):
            ops.cmd_fork(self.ws, self.db, 2, name="Last")

    def test_dry_run_changes_nothing(self):
        before = json.dumps(self.db.rows, sort_keys=True)
        r = ops.cmd_fork(self.ws, self.db, 2, dry_run=True)
        self.assertTrue(r["ok"])
        self.assertTrue(r["dry_run"])
        self.assertEqual(json.dumps(self.db.rows, sort_keys=True), before)
        self.assertFalse(self.ws.ledger_path.exists())
        self.assertEqual(self.backups(), [])
        self.assertTrue(self.db.writes[-1][-1])      # dry_run flag reached the database


class WriteTest(OpsTest):
    def fork(self):
        return ops.cmd_fork(self.ws, self.db, 2)["copy_id"]

    def test_refused_on_original(self):
        with self.assertRaises(ops.Refused) as cm:
            ops.cmd_write(self.ws, self.db, 2, GOOD)
        self.assertIn("fork", str(cm.exception))
        self.assertEqual(self.db.get_script(2)["code"], ORIG_CODE)
        self.assertFalse([w for w in self.db.writes if w[0] == "set_code"])

    def test_refused_on_lint_error_accepted_with_force(self):
        cid = self.fork()
        with self.assertRaises(ops.Refused):
            ops.cmd_write(self.ws, self.db, cid, BAD)
        self.assertEqual(self.db.get_script(cid)["code"], ORIG_CODE)
        r = ops.cmd_write(self.ws, self.db, cid, BAD, force=True)
        self.assertTrue(r["forced"])
        self.assertGreater(r["errors"], 0)
        self.assertEqual(self.db.get_script(cid)["code"], BAD)

    def test_clean_code_written_with_crlf_and_backup(self):
        cid = self.fork()
        n_before = len(self.backups())
        r = ops.cmd_write(self.ws, self.db, cid, GOOD_LF + HEB.join(["; ", "\n"]))
        json.dumps(r)
        stored = self.db.get_script(cid)["code"]
        self.assertNotIn("\n", stored.replace("\r\n", ""))
        self.assertTrue(stored.startswith(GOOD))
        self.assertIn(HEB, stored)
        self.assertEqual(r["errors"], 0)
        self.assertIn("next_step", r)
        self.assertEqual(len(self.backups()), n_before + 1)
        self.assertEqual(self.db.get_script(2)["code"], ORIG_CODE)
        self.assertEqual(r["name"], "Alpha (kit)")

    def test_js_row_uses_js_linter(self):
        cid = self.fork()
        self.db.get_script  # keep API use explicit
        for x in self.db.rows:
            if x["id"] == cid:
                x["macro_type"] = 1
        r = ops.cmd_write(self.ws, self.db, cid, "var a = 1;\n")
        self.assertEqual(r["errors"], 0)

    def test_rguid_recheck(self):
        cid = self.fork()
        for x in self.db.rows:
            if x["id"] == cid:
                x["rguid"] = "00000000-0000-0000-0000-000000000000"
        with self.assertRaises(ops.Refused):
            ops.cmd_write(self.ws, self.db, cid, GOOD)

    def test_missing_row(self):
        cid = self.fork()
        self.db.rows = [x for x in self.db.rows if x["id"] != cid]
        with self.assertRaises(ops.Refused):
            ops.cmd_write(self.ws, self.db, cid, GOOD)

    def test_dry_run(self):
        cid = self.fork()
        before = json.dumps(self.db.rows, sort_keys=True)
        n = len(self.backups())
        led = self.ws.ledger_path.read_text(encoding="utf-8")
        r = ops.cmd_write(self.ws, self.db, cid, GOOD, dry_run=True)
        self.assertTrue(r["ok"])
        self.assertEqual(json.dumps(self.db.rows, sort_keys=True), before)
        self.assertEqual(len(self.backups()), n)
        self.assertEqual(self.ws.ledger_path.read_text(encoding="utf-8"), led)
        self.assertTrue(self.db.writes[-1][-1])


class RestoreTest(OpsTest):
    def test_restore_by_copy_and_original_and_twice(self):
        r = ops.cmd_fork(self.ws, self.db, 2)
        cid = r["copy_id"]
        for first in (cid, 2):
            self.db.get_script  # noqa
            res = ops.cmd_restore(self.ws, self.db, first)
            json.dumps(res)
            self.assertTrue(res["ok"])
            self.assertTrue(self.db.get_script(cid)["disabled"])
            self.assertFalse(self.db.get_script(2)["disabled"])
            self.assertEqual(self.ws.created(cid)["status"], "off")
            self.assertEqual(self.db.get_script(2)["code"], ORIG_CODE)
            res = ops.cmd_restore(self.ws, self.db, first)     # idempotent
            self.assertTrue(res["ok"])
            self.assertFalse(self.db.get_script(2)["disabled"])
            # re-fork for the next round
            if first == cid:
                cid = ops.cmd_fork(self.ws, self.db, 2)["copy_id"]
        self.assertEqual(len(self.db.rows), 6)   # nothing deleted

    def test_restore_original_that_was_disabled(self):
        r = ops.cmd_fork(self.ws, self.db, 4)
        ops.cmd_restore(self.ws, self.db, r["copy_id"])
        self.assertTrue(self.db.get_script(4)["disabled"])

    def test_restore_when_copy_gone(self):
        r = ops.cmd_fork(self.ws, self.db, 2)
        self.db.rows = [x for x in self.db.rows if x["id"] != r["copy_id"]]
        res = ops.cmd_restore(self.ws, self.db, 2)
        self.assertFalse(res["copy_present"])
        self.assertTrue(res["notes"])
        self.assertFalse(self.db.get_script(2)["disabled"])

    def test_restore_unknown_refused(self):
        with self.assertRaises(ops.Refused):
            ops.cmd_restore(self.ws, self.db, 1)

    def test_dry_run(self):
        r = ops.cmd_fork(self.ws, self.db, 2)
        before = json.dumps(self.db.rows, sort_keys=True)
        led = self.ws.ledger_path.read_text(encoding="utf-8")
        res = ops.cmd_restore(self.ws, self.db, r["copy_id"], dry_run=True)
        self.assertTrue(res["ok"])
        self.assertEqual(json.dumps(self.db.rows, sort_keys=True), before)
        self.assertEqual(self.ws.ledger_path.read_text(encoding="utf-8"), led)


class StatusTest(OpsTest):
    def test_baseline_once_and_excludes_ledger(self):
        n = ops.baseline(self.ws, self.db)
        self.assertEqual(n, 4)
        self.assertEqual(ops.baseline(self.ws, self.db), 0)
        sha = self.ws.ledger()["baseline"]["2"]["sha"]
        self.assertEqual(sha, code_sha(ORIG_CODE))
        self.db.get_script  # noqa
        for x in self.db.rows:
            if x["id"] == 2:
                x["code"] = "changed"
        self.assertEqual(ops.baseline(self.ws, self.db), 0)          # never overwritten
        self.assertEqual(self.ws.ledger()["baseline"]["2"]["sha"], sha)

    def test_status_clean_after_fork_and_write(self):
        cid = ops.cmd_fork(self.ws, self.db, 2)["copy_id"]
        ops.cmd_write(self.ws, self.db, cid, GOOD)
        st = ops.cmd_status(self.ws, self.db)
        json.dumps(st)
        self.assertTrue(st["ok"])
        self.assertEqual(st["originals_changed"], [])
        self.assertEqual(st["originals_missing"], [])
        self.assertEqual([r["id"] for r in st["created"]], [cid])
        row = st["created"][0]
        self.assertTrue(row["exists"])
        self.assertFalse(row["disabled"])
        self.assertEqual(row["ordinal"], 3)
        self.assertNotIn(cid, [int(k) for k in self.ws.ledger()["baseline"]])

    def test_status_detects_changed_and_missing_original(self):
        ops.cmd_fork(self.ws, self.db, 2)
        for x in self.db.rows:
            if x["id"] == 2:
                x["code"] = "altered behind the back"
        self.db.rows = [x for x in self.db.rows if x["id"] != 1]
        st = ops.cmd_status(self.ws, self.db)
        self.assertEqual(st["originals_changed"], [2])
        self.assertEqual(st["originals_missing"], [1])

    def test_status_copy_gone(self):
        cid = ops.cmd_fork(self.ws, self.db, 2)["copy_id"]
        self.db.rows = [x for x in self.db.rows if x["id"] != cid]
        st = ops.cmd_status(self.ws, self.db)
        self.assertFalse(st["created"][0]["exists"])


class LintTextTest(unittest.TestCase):
    def test_findings_shape(self):
        self.assertEqual([f for f in ops.lint_text(GOOD, 0) if f["severity"] == "error"], [])
        bad = ops.lint_text(BAD, 0)
        self.assertTrue([f for f in bad if f["severity"] == "error"])
        json.dumps(bad)
        self.assertIsInstance(ops.lint_text("var a = 1;\n", 1), list)


if __name__ == "__main__":
    unittest.main()
