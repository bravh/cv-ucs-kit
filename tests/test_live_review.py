"""Tests for tools/cvlive/review.py on FakeDatabase and a temporary Workspace."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parent
sys.path.insert(0, str(KIT / "tools"))
sys.path.insert(0, str(HERE))

from cvlive import review  # noqa: E402
from cvlive.workspace import Workspace  # noqa: E402
from live_fake import FakeDatabase, make_row  # noqa: E402

M_OK = ";Trims doors\nFor Each DOR Part\nDY -= 3mm\n"


def js(code, **kw):
    kw.setdefault("macro_type", 1)
    kw.setdefault("apply_type", 1)
    kw.setdefault("apply_condition", "CAB")
    return dict(code=code, **kw)


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.ws = Workspace(root=self._tmp.name)

    def run_review(self, rows, include_disabled=True):
        db = FakeDatabase([make_row(i + 1, i + 1, r.pop("name", "Script %d" % (i + 1)), **r)
                           for i, r in enumerate(rows)])
        review.export_scripts(self.ws, db, include_disabled=include_disabled)
        return review.review(self.ws)

    @staticmethod
    def codes(result, which=("notes",)):
        out = []
        for s in result["scripts"]:
            for w in which:
                out += [x["code"] for x in s[w]]
        return out

    def sys_codes(self, result):
        return [x["code"] for x in result["system"]]


class Export(Base):
    def test_files_index_and_language(self):
        db = FakeDatabase([make_row(1, 1, "A", "x\r\ny\r\n"), make_row(2, 2, "B", **js("// hi\n"))])
        entries = review.export_scripts(self.ws, db)
        self.assertEqual([e["language"] for e in entries], ["ucs-m", "ucs-js"])
        self.assertEqual((self.ws.scripts_dir / "1.ucs").read_bytes(), b"x\ny\n")
        index = json.loads((self.ws.scripts_dir / "index.json").read_text(encoding="utf-8"))
        self.assertEqual(index[1]["apply_condition"], "CAB")
        self.assertEqual(index[1]["file"], "2.ucs")
        self.assertFalse(index[0]["created_by_kit"])

    def test_disabled_skipped_unless_asked(self):
        db = FakeDatabase([make_row(1, 1, "A", "x"), make_row(2, 2, "B", "y", disabled=True)])
        self.assertEqual(len(review.export_scripts(self.ws, db)), 1)
        self.assertEqual(len(review.export_scripts(self.ws, db, include_disabled=True)), 2)

    def test_stale_file_removed(self):
        db = FakeDatabase([make_row(1, 1, "A", "x"), make_row(2, 2, "B", "y")])
        review.export_scripts(self.ws, db)
        self.assertTrue((self.ws.scripts_dir / "2.ucs").exists())
        db.rows = db.rows[:1]
        review.export_scripts(self.ws, db)
        self.assertFalse((self.ws.scripts_dir / "2.ucs").exists())
        self.assertTrue((self.ws.scripts_dir / "1.ucs").exists())

    def test_created_by_kit_from_ledger(self):
        db = FakeDatabase([make_row(1, 1, "A", "x"), make_row(2, 2, "A (kit)", "x")])
        self.ws.add_created({"id": 2, "rguid": db.rows[1]["rguid"], "name": "A (kit)", "kind": "copy",
                             "of": 1, "original_disabled": False, "created": "t", "status": "on"})
        entries = review.export_scripts(self.ws, db)
        self.assertEqual([e["created_by_kit"] for e in entries], [False, True])

    def test_hebrew_name_survives(self):
        name = "דלת"
        db = FakeDatabase([make_row(1, 1, name, "x")])
        review.export_scripts(self.ws, db)
        text = (self.ws.scripts_dir / "index.json").read_text(encoding="utf-8")
        self.assertIn(name, text)
        self.assertEqual(json.loads(text)[0]["name"], name)

    def test_review_needs_no_database_and_never_writes(self):
        db = FakeDatabase([make_row(1, 1, "A", M_OK)])
        review.export_scripts(self.ws, db)
        db.writes.clear()
        result = review.review(self.ws)     # no db passed at all
        self.assertEqual(result["totals"]["scripts"], 1)
        self.assertEqual(db.writes, [])

    def test_review_without_export(self):
        result = review.review(self.ws)
        self.assertEqual(self.sys_codes(result), ["no-export"])


class PerScript(Base):
    def test_linter_findings_use_language_from_macro_type(self):
        # the same text: in UCS:M "EndIf" is an error, in UCS:JS it is not read as UCS:M
        bad = ";x\nFor Each DOR Part\nIf U_A == 1 Then\nQTY = 0\nEndIf\n"
        r = self.run_review([dict(code=bad)])
        self.assertEqual(r["scripts"][0]["language"], "ucs-m")
        self.assertIn("m-endif", [f["rule"] for f in r["scripts"][0]["findings"]])
        r = self.run_review([js("// x\nvar a = 1;\n")])
        self.assertEqual(r["scripts"][0]["language"], "ucs-js")
        self.assertNotIn("m-endif", [f["rule"] for f in r["scripts"][0]["findings"]])

    def test_clipboard_unguarded(self):
        r = self.run_review([js("// x\n_cvSystem.CopyToClipboard('a');\n")])
        self.assertIn("clipboard-unguarded", self.codes(r))
        note = r["scripts"][0]["notes"][0]
        self.assertEqual(note["line"], 2)
        self.assertEqual(note["severity"], "warning")

    def test_clipboard_guarded_variants(self):
        guarded = [
            "// x\nvar DEBUG = false;\nif (DEBUG) {\n    _cvSystem.CopyToClipboard('a');\n}\n",
            "// x\nif (DEBUG) _cvSystem.CopyToClipboard('a');\n",
            "// x\nif (DEBUG) {\n    if (other) {\n        _cvSystem.CopyToClipboard('a');\n    }\n}\n",
            "// x\nif (!DEBUG) return;\n_cvSystem.CopyToClipboard('a');\n",
            "// x\nDEBUG && _cvSystem.CopyToClipboard('a');\n",
            "// x\nfunction dump() {\n    _cvSystem.CopyToClipboard('a');\n}\nif (DEBUG) {\n    dump();\n}\n",
        ]
        for code in guarded:
            r = self.run_review([js(code)])
            self.assertNotIn("clipboard-unguarded", self.codes(r), code)

    def test_clipboard_unguarded_variants(self):
        bad = [
            "// x\nif (DEBUG) {\n    a();\n}\n_cvSystem.CopyToClipboard('a');\n",
            "// x\nfunction dump() {\n    _cvSystem.CopyToClipboard('a');\n}\ndump();\n",
            "// x\ntry {\n    work();\n} finally {\n    _cvSystem.CopyToClipboard('a');\n}\n",
        ]
        for code in bad:
            r = self.run_review([js(code)])
            self.assertIn("clipboard-unguarded", self.codes(r), code)

    def test_clipboard_in_comment_ignored(self):
        r = self.run_review([js("// _cvSystem.CopyToClipboard('a');\nvar a = 1;\n")])
        self.assertNotIn("clipboard-unguarded", self.codes(r))

    def test_alert_unguarded(self):
        r = self.run_review([js("// x\nalert('hi');\n")])
        self.assertIn("alert-unguarded", self.codes(r))
        r = self.run_review([js("// x\nif (bad) {\n    _cvSystem.Alert('hi');\n}\n")])
        self.assertNotIn("alert-unguarded", self.codes(r))

    def test_js_no_apply_condition(self):
        r = self.run_review([js("// x\nvar a = 1;\n", apply_condition="")])
        self.assertIn("js-no-apply-condition", self.codes(r))
        r = self.run_review([js("// x\nvar a = 1;\n", apply_condition=None)])
        self.assertIn("js-no-apply-condition", self.codes(r))
        r = self.run_review([js("// x\nvar a = 1;\n")])
        self.assertNotIn("js-no-apply-condition", self.codes(r))

    def test_prebuild_on_part_change(self):
        r = self.run_review([dict(code=";x\nFor Each DOR Part\nDX = 500mm\n", prebuild=True)])
        self.assertIn("prebuild-on-part-change", self.codes(r))
        r = self.run_review([dict(code=";x\nFor Each CAB Assembly\nESHAPL = 2\n", prebuild=True)])
        self.assertNotIn("prebuild-on-part-change", self.codes(r))
        r = self.run_review([dict(code=";x\nFor Each DOR Part\nDX = 500mm\n", prebuild=False)])
        self.assertNotIn("prebuild-on-part-change", self.codes(r))
        r = self.run_review([js("// x\n_this.CreateChild(OBJ_PART, 'FS');\n", prebuild=True)])
        self.assertIn("prebuild-on-part-change", self.codes(r))

    def test_empty_and_long_script(self):
        r = self.run_review([dict(code=""), dict(code=";only a comment\n")])
        self.assertEqual(self.codes(r).count("empty-script"), 2)
        r = self.run_review([dict(code=";x\nFor Each DOR Part\n" + "DY -= 1mm\n" * 450)])
        self.assertIn("long-script", self.codes(r))
        r = self.run_review([dict(code=M_OK)])
        self.assertNotIn("long-script", self.codes(r))
        self.assertNotIn("empty-script", self.codes(r))

    def test_divider_has_no_script_notes(self):
        r = self.run_review([dict(name="--- doors ---", code="", type_id=4, type="Divider")])
        self.assertEqual(r["scripts"][0]["notes"], [])
        self.assertEqual(r["scripts"][0]["findings"], [])


class System(Base):
    def test_same_name(self):
        r = self.run_review([dict(name="Doors", code=M_OK), dict(name="doors", code=M_OK + "DY -= 1mm\n")])
        self.assertIn("same-name", self.sys_codes(r))
        r = self.run_review([dict(name="Doors", code=M_OK), dict(name="doors", code=M_OK, disabled=True)])
        self.assertNotIn("same-name", self.sys_codes(r))

    def test_leftover_copy(self):
        r = self.run_review([dict(name="Doors", code=M_OK),
                             dict(name="Doors (kit)", code=M_OK, disabled=True)])
        self.assertIn("leftover-copy", self.sys_codes(r))
        # the normal state after a fork (original off, copy on) is not a left-over
        r = self.run_review([dict(name="Doors", code=M_OK, disabled=True),
                             dict(name="Doors (kit)", code=M_OK)])
        self.assertNotIn("leftover-copy", self.sys_codes(r))
        r = self.run_review([dict(name="Doors", code=M_OK), dict(name="Other", code=M_OK, disabled=True)])
        self.assertNotIn("leftover-copy", self.sys_codes(r))

    def test_same_parameter_same_target(self):
        a = ";a\nFor Each DOR Part\nDY -= 3mm\n"
        b = ";b\nFor Each DOR Part\nDY = 10mm\n"
        r = self.run_review([dict(name="First", code=a), dict(name="Second", code=b)])
        item = [x for x in r["system"] if x["code"] == "same-parameter-same-target"]
        self.assertEqual(len(item), 1)
        self.assertIn("First", item[0]["message"])
        self.assertIn("Second", item[0]["message"])
        self.assertIn("#2", item[0]["message"])          # the later one wins
        other = ";b\nFor Each DWR Part\nDY = 10mm\n"
        r = self.run_review([dict(name="First", code=a), dict(name="Second", code=other)])
        self.assertNotIn("same-parameter-same-target", self.sys_codes(r))

    def test_same_parameter_js(self):
        a = "// a\n_this.SetParameter('U_X', 1);\n"
        r = self.run_review([js(a, name="One"), js(a, name="Two")])
        self.assertIn("same-parameter-same-target", self.sys_codes(r))
        r = self.run_review([js(a, name="One"), js(a, name="Two", apply_condition="DOR|DWR")])
        self.assertNotIn("same-parameter-same-target", self.sys_codes(r))

    def test_empty_divider(self):
        div = dict(code="", type_id=4, type="Divider")
        r = self.run_review([dict(div, name="One"), dict(name="S", code=M_OK, disabled=True),
                             dict(div, name="Two"), dict(name="T", code=M_OK)])
        items = [x for x in r["system"] if x["code"] == "empty-divider"]
        self.assertEqual(len(items), 1)
        self.assertIn("One", items[0]["message"])

    def test_counts(self):
        r = self.run_review([dict(code=M_OK), js("// x\nvar a = 1;\n", disabled=True)])
        t = r["totals"]
        self.assertEqual((t["scripts"], t["enabled"], t["disabled"]), (2, 1, 1))
        self.assertEqual(t["by_language"], {"ucs-m": 1, "ucs-js": 1})
        self.assertEqual(t["by_type"], {"Modify": 2})


class Format(Base):
    def test_worst_first_and_limit(self):
        bad = ";x\nFor Each DOR Part\nIf U_A == 1 Then\nQTY = 0\nEndIf\n"
        r = self.run_review([dict(name="Fine", code=M_OK), dict(name="Hint", code=""),
                             dict(name="Broken", code=bad)])
        text = review.format_review(r)
        self.assertLess(text.index("Broken"), text.index("Hint"))
        self.assertIn("1 scripts have no findings", text)
        limited = review.format_review(r, limit=1)
        self.assertIn("Broken", limited)
        self.assertNotIn("#2 Hint", limited)
        self.assertIn("more scripts", limited)


if __name__ == "__main__":
    unittest.main()
