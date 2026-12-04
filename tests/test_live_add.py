"""Tests for ops.cmd_add and ops.cmd_switch on FakeDatabase and a temporary Workspace."""
import json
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

M_CODE = "If DX > 600 Then\r\n    DX = 600\r\nEnd If\r\n"
M_BAD = "If DX > 600 Then\r\n"
JS_CODE = "// demo\r\nvar w = _this.DX;\r\n"


class AddCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ws = Workspace(root=Path(self.tmp.name) / "ws")
        self.db = FakeDatabase([make_row(1, 1, "First", "; one\r\n"),
                                make_row(2, 2, "Alpha", M_CODE, disabled=True)])

    def add(self, name="Brand new", code=M_CODE, lang="m", **kw):
        return ops.cmd_add(self.ws, self.db, name, code, lang, **kw)

    def assertRefused(self, *args, **kw):
        before = [dict(r) for r in self.db.rows]
        with self.assertRaises(ops.Refused):
            self.add(*args, **kw)
        self.assertEqual(len(self.db.rows), len(before))
        self.assertEqual(self.ws.ledger()["created"], [])


class AddTest(AddCase):
    def test_lint_fixtures_are_what_the_tests_assume(self):
        self.assertEqual(ops.lint_text(M_CODE, 0), [])
        self.assertTrue([f for f in ops.lint_text(M_BAD, 0) if f["severity"] == "error"])
        self.assertEqual(ops.lint_text(JS_CODE, 1), [])

    def test_classic_script_is_added_off_and_last(self):
        hashes = {r["id"]: code_sha(r["code"]) for r in self.db.rows}
        r = self.add()
        json.dumps(r)
        self.assertTrue(r["ok"])
        self.assertEqual((r["language"], r["type"], r["enabled"]), ("UCS:M", "modify", False))
        self.assertEqual(r["errors"], 0)
        self.assertFalse(r["forced"])
        self.assertIn("last in the list", r["position"])
        self.assertIn("User Created Standards", r["next_step"])
        row = self.db.get_script(r["id"])
        self.assertTrue(row["disabled"])
        self.assertEqual(row["ordinal"], 3)
        self.assertEqual(row["ordinal"], max(x["ordinal"] for x in self.db.rows))
        self.assertIsNone(row["apply_type"])
        self.assertIsNone(row["apply_condition"])
        self.assertEqual((row["macro_type"], row["type_id"], row["prebuild"]), (0, 2, False))
        self.assertEqual(row["code"], M_CODE)
        e = self.ws.created(r["id"])
        self.assertEqual((e["kind"], e["status"], e["of"]), ("new", "off", None))
        self.assertEqual(e["rguid"], r["rguid"])
        for i, sha in hashes.items():
            self.assertEqual(code_sha(self.db.get_script(i)["code"]), sha)
        self.assertTrue(ops.cmd_status(self.ws, self.db)["originals_preserved"])

    def test_on_adds_it_switched_on(self):
        r = self.add(on=True)
        self.assertTrue(r["enabled"])
        self.assertFalse(self.db.get_script(r["id"])["disabled"])
        self.assertEqual(self.ws.created(r["id"])["status"], "on")

    def test_type_and_prebuild(self):
        for name, tid in (("add", 1), ("modify", 2), ("delete", 3)):
            r = self.add(name="T " + name, type_name=name, prebuild=True)
            row = self.db.get_script(r["id"])
            self.assertEqual((row["type_id"], row["prebuild"]), (tid, True))

    def test_code_is_stored_with_crlf(self):
        r = self.add(code="If DX > 600 Then\n    DX = 600\nEnd If\n")
        self.assertEqual(self.db.get_script(r["id"])["code"], M_CODE)

    def test_js_for_cabinets_defaults_to_cab(self):
        r = self.add(code=JS_CODE, lang="js", apply_class="cabinet")
        row = self.db.get_script(r["id"])
        self.assertEqual((row["apply_type"], row["apply_condition"], row["macro_type"]), (1, "CAB", 1))
        self.assertEqual((r["language"], r["apply_class"], r["apply_to"]), ("UCS:JS", "cabinet", "CAB"))

    def test_js_for_cabinets_with_names(self):
        r = self.add(code=JS_CODE, lang="js", apply_class="cabinet", apply_to="B2D")
        self.assertEqual(self.db.get_script(r["id"])["apply_condition"], "B2D")

    def test_js_for_parts_keeps_the_names(self):
        r = self.add(code=JS_CODE, lang="js", apply_class="part", apply_to=" DOR | DWR ")
        row = self.db.get_script(r["id"])
        self.assertEqual((row["apply_type"], row["apply_condition"]), (3, "DOR|DWR"))
        r = self.add(name="Other", code=JS_CODE, lang="js", apply_class="part", apply_to="S_DSLAB")
        self.assertEqual(self.db.get_script(r["id"])["apply_condition"], "S_DSLAB")

    def test_refusals_insert_nothing(self):
        self.assertRefused(lang="vb")
        self.assertRefused(type_name="move")
        self.assertRefused(apply_class="cabinet")                       # m names its own target
        self.assertRefused(apply_to="DOR")
        self.assertRefused(code=JS_CODE, lang="js")                     # class missing
        self.assertRefused(code=JS_CODE, lang="js", apply_class="shelf")
        self.assertRefused(code=JS_CODE, lang="js", apply_class="part")  # names missing
        for bad in ("DOR|", "1DOR", "DO R", "DOR;DROP", "", " | "):
            self.assertRefused(code=JS_CODE, lang="js", apply_class="part", apply_to=bad)
        self.assertRefused(name="")
        self.assertRefused(name="   ")
        self.assertRefused(name="x" * 62)
        self.assertRefused(name="ALPHA")
        self.assertRefused(code="")
        self.assertRefused(code=" \r\n \t\n")
        self.assertRefused(code=M_BAD)

    def test_name_of_61_characters_is_accepted_and_not_cut(self):
        r = self.add(name=" " + "n" * 61 + " ")
        self.assertEqual(self.db.get_script(r["id"])["name"], "n" * 61)

    def test_the_refusal_messages_say_what_is_wrong(self):
        with self.assertRaises(ops.Refused) as cm:
            self.add(apply_class="part")
        self.assertIn("apply_class and apply_to must not be given", str(cm.exception))
        with self.assertRaises(ops.Refused) as cm:
            self.add(name="alpha")
        self.assertEqual(str(cm.exception), "a script named 'alpha' already exists.")

    def test_force_lets_a_lint_error_through(self):
        r = self.add(code=M_BAD, force=True)
        self.assertTrue(r["forced"])
        self.assertGreaterEqual(r["errors"], 1)
        self.assertEqual(self.db.get_script(r["id"])["code"], M_BAD)

    def test_dry_run_changes_nothing(self):
        r = self.add(dry_run=True)
        self.assertTrue(r["dry_run"])
        self.assertEqual(len(self.db.rows), 2)
        self.assertEqual(self.ws.ledger()["created"], [])
        self.assertIsNone(self.ws.created(r["id"]))

    def test_baseline_records_the_originals_first(self):
        r = self.add()
        self.assertEqual(r["baseline_added"], 2)
        self.assertEqual(sorted(self.ws.ledger()["baseline"]), ["1", "2"])


class SwitchTest(AddCase):
    def test_on_then_off_changes_only_that_row(self):
        new = self.add()["id"]
        before = {r["id"]: (r["disabled"], r["ordinal"], code_sha(r["code"])) for r in self.db.rows
                  if r["id"] != new}
        r = ops.cmd_switch(self.ws, self.db, new, True)
        self.assertTrue(r["enabled"])
        self.assertEqual(r["name"], "Brand new")
        self.assertFalse(self.db.get_script(new)["disabled"])
        self.assertEqual(self.ws.created(new)["status"], "on")
        r = ops.cmd_switch(self.ws, self.db, new, False)
        self.assertFalse(r["enabled"])
        self.assertTrue(self.db.get_script(new)["disabled"])
        self.assertEqual(self.ws.created(new)["status"], "off")
        after = {r["id"]: (r["disabled"], r["ordinal"], code_sha(r["code"])) for r in self.db.rows
                 if r["id"] != new}
        self.assertEqual(before, after)

    def test_refuses_an_original(self):
        with self.assertRaises(ops.Refused) as cm:
            ops.cmd_switch(self.ws, self.db, 1, False)
        self.assertIn("original", str(cm.exception))
        self.assertFalse(self.db.get_script(1)["disabled"])

    def test_refuses_a_copy(self):
        copy_id = ops.cmd_fork(self.ws, self.db, 1)["copy_id"]
        with self.assertRaises(ops.Refused) as cm:
            ops.cmd_switch(self.ws, self.db, copy_id, False)
        self.assertIn("restore", str(cm.exception))
        self.assertFalse(self.db.get_script(copy_id)["disabled"])

    def test_refuses_the_probe(self):
        self.db.rows.append(make_row(9, 3, "Probe row", "x", disabled=True))
        self.ws.add_created({"id": 9, "rguid": self.db.get_script(9)["rguid"], "name": "Probe row",
                             "kind": "probe", "of": None, "original_disabled": None,
                             "created": "t", "status": "off"})
        with self.assertRaises(ops.Refused) as cm:
            ops.cmd_switch(self.ws, self.db, 9, True)
        self.assertIn("probe", str(cm.exception))

    def test_refuses_a_changed_rguid_and_a_missing_row(self):
        new = self.add()["id"]
        self.ws.update_created(new, rguid="00000000-0000-0000-0000-000000000001")
        with self.assertRaises(ops.Refused):
            ops.cmd_switch(self.ws, self.db, new, True)
        self.assertTrue(self.db.get_script(new)["disabled"])
        self.db.rows = [r for r in self.db.rows if r["id"] != new]
        with self.assertRaises(ops.Refused):
            ops.cmd_switch(self.ws, self.db, new, True)

    def test_dry_run_changes_nothing(self):
        new = self.add()["id"]
        r = ops.cmd_switch(self.ws, self.db, new, True, dry_run=True)
        self.assertTrue(r["dry_run"])
        self.assertTrue(self.db.get_script(new)["disabled"])
        self.assertEqual(self.ws.created(new)["status"], "off")


class NewRowWithOtherCommandsTest(AddCase):
    def test_restore_switches_a_new_row_off(self):
        new = self.add(on=True)["id"]
        r = ops.cmd_restore(self.ws, self.db, new)
        self.assertTrue(r["ok"])
        self.assertIsNone(r["original_id"])
        self.assertTrue(self.db.get_script(new)["disabled"])
        self.assertEqual(self.ws.created(new)["status"], "off")
        self.assertTrue(ops.cmd_status(self.ws, self.db)["originals_preserved"])

    def test_write_to_a_new_row_works(self):
        new = self.add()["id"]
        r = ops.cmd_write(self.ws, self.db, new, "If DX > 500 Then\n    DX = 500\nEnd If\n")
        self.assertTrue(r["ok"])
        self.assertIn("DX = 500", self.db.get_script(new)["code"])
        self.assertTrue(ops.cmd_status(self.ws, self.db)["originals_preserved"])


if __name__ == "__main__":
    unittest.main()
