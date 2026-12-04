"""Cabinet Vision's working copies of scripts: the tool puts a stale one aside after a write."""
import sys
import tempfile
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "tools"))
sys.path.insert(0, str(KIT / "tests"))

from cvlive import drafts, ops, probe  # noqa: E402
from cvlive.workspace import Workspace  # noqa: E402
from live_fake import FakeDatabase, make_row  # noqa: E402

BOM = b"\xef\xbb\xbf"


def wrapped(fn, code):
    # the shape seen in a real working copy: wrapper line, brace, blank line, code, blank line, brace
    return BOM + ("function %s()\r\n{\r\n\r\n%s\r\n\r\n}" % (fn, code)).encode("utf-8")


class DraftCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ws = Workspace(Path(self.tmp.name) / "work")
        self.cv = Path(self.tmp.name) / "cv" / "Temp" / "UCSJS"
        self.cv.mkdir(parents=True)
        self.ws.ensure()
        self.ws.save_config({drafts.CONFIG_KEY: [str(self.cv)]})

    def put(self, fname, code):
        (self.cv / fname).write_bytes(wrapped(fname[:-3], code))
        return self.cv / fname

    # ------------------------------------------------------------- names
    def test_file_name_as_seen_in_the_program(self):
        self.assertEqual(drafts.file_names("cv-ucs-kit probe"), ["fncv_ucs_kit_probe.js"])
        self.assertEqual(drafts.file_names("Shelf rule (kit)"), ["fnShelf_rule__kit_.js"])

    def test_non_ascii_name_gives_both_spellings(self):
        names = drafts.file_names("דלת 1")
        self.assertEqual(len(names), 2)
        self.assertIn("fn____1.js", names)

    # ------------------------------------------------------------- set_aside
    def test_stale_copy_is_moved_into_the_backup_folder_not_deleted(self):
        f = self.put("fncv_ucs_kit_probe.js", "var old = 1;")
        res = drafts.set_aside(self.ws, "cv-ucs-kit probe", "var now = 2;")
        self.assertEqual(len(res), 1)
        self.assertTrue(res[0]["action"].startswith("moved to "))
        self.assertFalse(f.exists())
        kept = list(Path(self.ws.backup_dir).glob("*_draft_fncv_ucs_kit_probe.js"))
        self.assertEqual(len(kept), 1)
        self.assertIn(b"var old = 1;", kept[0].read_bytes())
        self.assertIsNone(drafts.note(res))

    def test_copy_with_the_same_text_is_left_alone(self):
        f = self.put("fncv_ucs_kit_probe.js", "var same = 1;\r\n")
        res = drafts.set_aside(self.ws, "cv-ucs-kit probe", "var same = 1;")
        self.assertEqual(res[0]["action"], "in step")
        self.assertTrue(f.exists())

    def test_dry_run_moves_nothing(self):
        f = self.put("fncv_ucs_kit_probe.js", "var old = 1;")
        res = drafts.set_aside(self.ws, "cv-ucs-kit probe", "x", dry_run=True)
        self.assertEqual(res[0]["action"], "would move")
        self.assertTrue(f.exists())

    def test_other_scripts_copies_are_never_touched(self):
        other = self.put("fnSomething_else.js", "var theirs = 1;")
        self.assertEqual(drafts.set_aside(self.ws, "cv-ucs-kit probe", "x"), [])
        self.assertTrue(other.exists())

    def test_working_folder_that_never_connected_touches_nothing(self):
        f = self.put("fncv_ucs_kit_probe.js", "var old = 1;")
        fresh = Workspace(Path(self.tmp.name) / "fresh")
        self.assertEqual(drafts.set_aside(fresh, "cv-ucs-kit probe", "x"), [])
        self.assertTrue(f.exists())

    def test_note_when_a_copy_could_not_be_moved(self):
        text = drafts.note([{"file": "f", "action": "could not move: denied"}])
        self.assertIn("answer No", text)

    # ------------------------------------------------------------- wired into the commands
    def test_write_puts_the_copys_stale_working_copy_aside(self):
        db = FakeDatabase([make_row(10, 1, "Door rule", "// a\n_this.SetParameter('U_X', 1);\n",
                                    macro_type=1, apply_condition="CAB", apply_type=1)])
        fork = ops.cmd_fork(self.ws, db, 10)
        f = self.put(drafts.file_names(fork["copy_name"])[0], "// what the editor last saw")
        res = ops.cmd_write(self.ws, db, fork["copy_id"], "// b\n_this.SetParameter('U_X', 2);\n")
        self.assertFalse(f.exists())
        self.assertTrue(res["working_copies"][0]["action"].startswith("moved to "))
        self.assertIsNone(res["note"])

    def test_probe_on_and_off_put_the_probes_working_copy_aside(self):
        db = FakeDatabase([make_row(10, 1, "Door rule", "DX = 1\r\n")])
        f = self.put("fncv_ucs_kit_probe.js", "// an older probe")
        res = probe.cmd_probe_on(self.ws, db)
        self.assertFalse(f.exists())
        self.assertEqual(len(res["working_copies"]), 1)
        f = self.put("fncv_ucs_kit_probe.js", "// the probe as the editor saw it")
        res = probe.cmd_probe_off(self.ws, db)
        self.assertFalse(f.exists())
        self.assertEqual(len(list(Path(self.ws.backup_dir).glob("*_draft_*"))), 2)


if __name__ == "__main__":
    unittest.main()
