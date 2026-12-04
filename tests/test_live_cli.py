"""The command line of the live tool, run against the in-memory database stand-in."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "tools"))
sys.path.insert(0, str(KIT / "tests"))

from cvlive import cli, probe  # noqa: E402
from cvlive.workspace import Workspace  # noqa: E402
from live_fake import FakeDatabase, make_row  # noqa: E402

M_CODE = "If DX > 600 Then\r\n    DX = 600\r\nEnd If\r\n"


class CliCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.work = self.tmp.name
        # belt and braces: even if --work were lost, nothing may land in the user's real folder
        old = os.environ.get("CVUCS_LIVE_DIR")
        os.environ["CVUCS_LIVE_DIR"] = str(Path(self.work) / "fallback")
        self.addCleanup(lambda: os.environ.pop("CVUCS_LIVE_DIR", None) if old is None
                        else os.environ.__setitem__("CVUCS_LIVE_DIR", old))
        self.db = FakeDatabase([
            make_row(10, 1, "Shelf rule", M_CODE),
            make_row(11, 2, "Second rule", "DY = 720\r\n"),
        ])
        self._old_db = cli._db
        cli._db = lambda args, ws: self.db
        self.addCleanup(lambda: setattr(cli, "_db", self._old_db))

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(["--work", self.work] + list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_work_folder_is_honoured_before_and_after_the_command(self):
        # a value given before the command was once wiped out by the command's own default
        for argv in (["--work", self.work, "probe", "make", "--out", str(Path(self.work) / "p.js")],
                     ["probe", "make", "--work", self.work, "--out", str(Path(self.work) / "p.js")]):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cli.main(argv), 0)
            self.assertTrue(Path(Workspace(self.work).switch_path).exists(), argv)
            probe.disarm(Workspace(self.work))
            self.assertFalse((Path(self.work) / "fallback").exists(), argv)

    def test_no_command_prints_help(self):
        code, out, _ = self.run_cli()
        self.assertEqual(code, cli.EXIT_USAGE)
        self.assertIn("fork", out)

    def test_every_command_has_help(self):
        for name in ("connect", "scripts", "review", "show", "fork", "write", "restore", "status",
                     "add", "switch", "probe", "grab", "dump", "system", "intro"):
            with self.assertRaises(SystemExit) as cm, contextlib.redirect_stdout(io.StringIO()):
                cli.main([name, "--help"])
            self.assertEqual(cm.exception.code, 0, name)

    def test_scripts_and_review(self):
        code, out, _ = self.run_cli("scripts", "--all")
        self.assertEqual(code, 0)
        self.assertIn("Shelf rule", out)
        code, out, _ = self.run_cli("review")
        self.assertEqual(code, 0)

    def test_show_one_script_and_a_missing_one(self):
        code, out, _ = self.run_cli("show", "10")
        self.assertEqual(code, 0)
        self.assertIn("DX = 600", out)
        code, _, err = self.run_cli("show", "999")
        self.assertEqual(code, cli.EXIT_USAGE)
        self.assertIn("999", err)

    def test_write_to_an_original_is_refused(self):
        f = Path(self.work) / "new.ucs"
        f.write_text("DX = 500\n", encoding="utf-8")
        code, _, err = self.run_cli("write", "10", "--file", str(f))
        self.assertEqual(code, cli.EXIT_REFUSED)
        self.assertIn("refused", err)
        self.assertEqual(self.db.get_script(10)["code"], M_CODE)

    def test_fork_write_restore_round_trip(self):
        code, out, _ = self.run_cli("--json", "fork", "10", "--dry-run")
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["dry_run"])
        self.assertEqual(len(self.db.rows), 2)

        code, out, _ = self.run_cli("--json", "fork", "10")
        copy_id = json.loads(out)["copy_id"]
        self.assertTrue(self.db.get_script(10)["disabled"])

        f = Path(self.work) / "new.ucs"
        f.write_text("If DX > 500 Then\n    DX = 500\nEnd If\n", encoding="utf-8")
        code, out, _ = self.run_cli("--json", "write", str(copy_id), "--file", str(f))
        self.assertEqual(code, 0, out)
        self.assertIn("DX = 500", self.db.get_script(copy_id)["code"])
        self.assertEqual(self.db.get_script(10)["code"], M_CODE)

        code, out, _ = self.run_cli("--json", "status")
        self.assertTrue(json.loads(out)["originals_preserved"])

        code, _, _ = self.run_cli("restore", str(copy_id))
        self.assertEqual(code, 0)
        self.assertFalse(self.db.get_script(10)["disabled"])
        self.assertTrue(self.db.get_script(copy_id)["disabled"])

    def test_add_from_a_file_then_switch(self):
        f = Path(self.work) / "new.ucs"
        f.write_text("If DX > 500 Then\n    DX = 500\nEnd If\n", encoding="utf-8")
        code, out, err = self.run_cli("add", "--name", "Cli new", "--file", str(f), "--lang", "m")
        self.assertEqual(code, 0, err)
        for words in ("name: Cli new", "language: UCS:M", "type: modify", "state: off", "position: last",
                      "next step:"):
            self.assertIn(words, out)
        row = self.db.list_scripts()[-1]
        self.assertEqual(row["name"], "Cli new")
        self.assertTrue(row["disabled"])
        code, out, _ = self.run_cli("--json", "switch", str(row["id"]), "on")
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["enabled"])
        self.assertFalse(self.db.get_script(row["id"])["disabled"])
        code, out, _ = self.run_cli("switch", str(row["id"]), "off", "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("dry run", out)
        self.assertFalse(self.db.get_script(row["id"])["disabled"])
        code, _, _ = self.run_cli("switch", str(row["id"]), "off")
        self.assertTrue(self.db.get_script(row["id"])["disabled"])

    def test_add_json_dry_run_inserts_nothing(self):
        f = Path(self.work) / "new.js"
        f.write_text("// demo\nvar w = _this.DX;\n", encoding="utf-8")
        code, out, _ = self.run_cli("--json", "add", "--name", "Js new", "--file", str(f), "--lang", "js",
                                    "--apply-class", "part", "--apply-to", "DOR|DWR", "--type", "add",
                                    "--dry-run")
        self.assertEqual(code, 0, out)
        res = json.loads(out)
        self.assertTrue(res["dry_run"])
        self.assertEqual((res["language"], res["apply_to"], res["type"]), ("UCS:JS", "DOR|DWR", "add"))
        self.assertEqual(len(self.db.rows), 2)
        self.assertEqual(Workspace(self.work).ledger()["created"], [])

    def test_add_refusal_exit_code_and_switch_of_an_original(self):
        f = Path(self.work) / "bad.ucs"
        f.write_text("If DX > 600 Then\n", encoding="utf-8")
        code, _, err = self.run_cli("add", "--name", "Bad", "--file", str(f), "--lang", "m")
        self.assertEqual(code, cli.EXIT_REFUSED)
        self.assertIn("refused", err)
        self.assertEqual(len(self.db.rows), 2)
        code, _, err = self.run_cli("switch", "10", "off")
        self.assertEqual(code, cli.EXIT_REFUSED)
        self.assertFalse(self.db.get_script(10)["disabled"])

    def test_refusal_as_json(self):
        f = Path(self.work) / "new.ucs"
        f.write_text("DX = 500\n", encoding="utf-8")
        code, out, _ = self.run_cli("--json", "write", "11", "--file", str(f))
        self.assertEqual(code, cli.EXIT_REFUSED)
        self.assertEqual(json.loads(out)["error"], "Refused")

    def test_dump_and_grab_without_a_report(self):
        code, _, err = self.run_cli("dump")
        self.assertEqual(code, cli.EXIT_USAGE)
        self.assertIn("grab", err)
        code, _, err = self.run_cli("grab")
        self.assertEqual(code, cli.EXIT_REFUSED)
        self.assertIn("no report file", err)

    def test_probe_on_then_off_leaves_nothing_armed(self):
        ws = Workspace(self.work)
        code, out, _ = self.run_cli("--json", "probe", "on", "--minutes", "5")
        self.assertEqual(code, 0, out)
        res = json.loads(out)
        self.assertFalse(res["clipboard"])
        self.assertTrue(Path(ws.switch_path).exists())
        self.assertNotIn("lipboard", self.db.get_script(res["id"])["code"])

        code, _, _ = self.run_cli("probe", "off")
        self.assertEqual(code, 0)
        self.assertFalse(Path(ws.switch_path).exists())
        row = self.db.get_script(res["id"])
        self.assertTrue(row["disabled"])
        self.assertEqual(row["code"], probe.PROBE_OFF_CODE)

    def test_probe_make_is_file_only_unless_asked(self):
        out_file = Path(self.work) / "probe.js"
        code, _, _ = self.run_cli("probe", "make", "--out", str(out_file))
        self.assertEqual(code, 0)
        self.assertNotIn("lipboard", out_file.read_text(encoding="ascii"))
        code, _, _ = self.run_cli("probe", "make", "--out", str(out_file), "--clipboard")
        self.assertIn("CopyToClipboard", out_file.read_text(encoding="ascii"))

    def test_probe_row_from_a_lost_working_folder_is_taken_back(self):
        # a probe row is in the database but this working folder knows nothing about it
        self.db.rows.append(make_row(50, 3, probe.PROBE_NAME, probe.PROBE_OFF_CODE, disabled=True,
                                     macro_type=1))
        code, out, _ = self.run_cli("--json", "probe", "on")
        self.assertEqual(code, 0, out)
        res = json.loads(out)
        self.assertEqual((res["action"], res["id"]), ("updated", 50))
        self.assertEqual(len(self.db.rows), 3)
        self.run_cli("probe", "off")

    def test_taking_the_probe_back_twice_keeps_one_ledger_entry(self):
        self.db.rows.append(make_row(50, 3, probe.PROBE_NAME, probe.PROBE_OFF_CODE, disabled=True,
                                     macro_type=1))
        ws = Workspace(self.work)
        first = probe.adopt_probe(ws, self.db)
        again = probe.adopt_probe(ws, self.db)
        self.assertEqual(first["id"], again["id"])
        self.assertEqual([e["id"] for e in ws.ledger()["created"]], [50])

    def test_foreign_script_with_the_probe_name_is_not_touched(self):
        self.db.rows.append(make_row(50, 3, probe.PROBE_NAME, "DX = 1\r\n"))
        code, _, err = self.run_cli("probe", "on")
        self.assertEqual(code, cli.EXIT_REFUSED)
        self.assertEqual(self.db.get_script(50)["code"], "DX = 1\r\n")
        self.assertFalse(Path(Workspace(self.work).switch_path).exists())

    # ------------------------------------------------------------------ system
    def fill_system(self):
        prow = lambda name, uses, top="1|100mm": {"name": name, "uses": uses, "owners": 2, "type_id": 8,  # noqa: E731
                                                  "values": 2, "top_value": top, "top_uses": 1}
        self.db.system = {
            "counts": [{"table": "Assembly", "rows": 2}],
            "param_types": [{"id": 8, "name": "Text"}],
            "catalogs": [{"id": 1, "name": "Demo catalog", "ordinal": 0, "cabinets": 2}],
            "cabinet_params": [prow("TOEH", 9), prow("U_TEST_GAP", 7)],
            "cabinets": [{"id": 1, "catalog_id": 1, "name": "Base 2 door", "description": ""}],
            "param_uses": [{"level": "cabinet", "owner_id": 1, "owner": "Base 2 door", "cabinet": "Base 2 door",
                            "catalog": "Demo catalog", "type_id": 8, "value": "1|100mm", "name": "U_TEST_GAP"}],
        }

    def test_system_summary_text_and_json(self):
        self.fill_system()
        code, out, _ = self.run_cli("system")
        self.assertEqual(code, 0)
        self.assertIn("Demo catalog", out)
        self.assertIn("U_TEST_GAP", out)
        self.assertNotIn("TOEH", out)                       # known to the kit: not listed as own
        self.assertTrue((Path(self.work) / "system" / "system.json").exists())
        code, out, _ = self.run_cli("--json", "system")
        res = json.loads(out)
        self.assertTrue(res["ok"])
        self.assertEqual(res["parameters"]["cabinet"], {"names": 2, "known": 1, "own": 1})
        self.assertTrue(res["file"].endswith("system.json"))

    def test_system_uses_the_snapshot_until_refreshed(self):
        self.fill_system()
        self.run_cli("system")
        self.db.system["cabinet_params"].append({"name": "U_LATER", "uses": 1, "owners": 1, "type_id": 8,
                                                 "values": 1, "top_value": "x", "top_uses": 1})
        _, out, _ = self.run_cli("system", "params")
        self.assertNotIn("U_LATER", out)
        _, out, _ = self.run_cli("system", "params", "--refresh")
        self.assertIn("U_LATER", out)

    def test_system_params(self):
        self.fill_system()
        code, out, _ = self.run_cli("system", "params", "test")
        self.assertEqual(code, 0)
        self.assertIn("U_TEST_GAP", out)
        self.assertNotIn("TOEH", out)
        code, out, _ = self.run_cli("--json", "system", "params", "--all", "--level", "cabinet")
        self.assertEqual([r["name"] for r in json.loads(out)["parameters"]], ["TOEH", "U_TEST_GAP"])

    def test_system_param_and_find(self):
        self.fill_system()
        code, out, _ = self.run_cli("system", "param", "U_TEST_GAP")
        self.assertEqual(code, 0)
        self.assertIn("1|100mm", out)
        self.assertIn("Base 2 door", out)
        code, out, _ = self.run_cli("--json", "system", "find", "base")
        self.assertEqual(json.loads(out)["matches"][0]["name"], "Base 2 door")

    def test_system_usage_errors(self):
        self.fill_system()
        code, _, err = self.run_cli("system", "param", "NOPE")
        self.assertEqual(code, cli.EXIT_USAGE)
        self.assertIn("NOPE", err)
        code, _, err = self.run_cli("system", "find")
        self.assertEqual(code, cli.EXIT_USAGE)
        self.assertTrue(err)
        code, _, _ = self.run_cli("system", "param")
        self.assertEqual(code, cli.EXIT_USAGE)

    def test_probe_make_uses_the_system_names(self):
        self.fill_system()
        self.run_cli("system")
        out_file = Path(self.work) / "probe.js"
        code, out, _ = self.run_cli("--json", "probe", "make", "--out", str(out_file))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["system_names"], 2)
        self.assertIn("U_TEST_GAP", out_file.read_text(encoding="ascii"))
        code, out, _ = self.run_cli("--json", "probe", "on")
        self.assertEqual(json.loads(out)["system_names"], 2)
        self.run_cli("probe", "off")


    # ------------------------------------------------------------------ the introduction
    def connect(self, *before):
        """Run `connect` with the database, the instance search and the folder search faked."""
        from cvlive import db, drafts
        olds = (db.Database, db.discover, drafts.find_dirs)
        db.Database = lambda server, database: self.db
        db.discover = lambda: [r"localhost\NAME"]
        drafts.find_dirs = lambda: []
        try:
            return self.run_cli(*(before + ("connect",)))
        finally:
            db.Database, db.discover, drafts.find_dirs = olds

    def test_first_connection_prints_the_introduction_once(self):
        code, out, _ = self.connect()
        self.assertEqual(code, 0)
        self.assertIn("first connection: True", out)
        self.assertIn("FIRST CONNECTION ON THIS COMPUTER", out)
        # what the user must hear before being asked for it
        for words in ("do not need to program", "in the user's own language", "open any script and close it",
                      "move a cabinet", "text you did not copy", "clipboard", "never change or delete",
                      "beta"):
            self.assertIn(words, out)
        self.assertIn(str(Path(self.work)), out)             # where the tool keeps its files
        stamp = Workspace(self.work).config()["introduced"]
        code, out, _ = self.connect()                        # the second connection: a pointer only
        self.assertEqual(code, 0)
        self.assertIn("first connection: False", out)
        self.assertNotIn("FIRST CONNECTION", out)
        self.assertIn("live.py intro", out)
        self.assertEqual(Workspace(self.work).config()["introduced"], stamp)

    def test_first_connection_as_json(self):
        code, out, _ = self.connect("--json")
        res = json.loads(out)
        self.assertTrue(res["first_connection"])
        self.assertGreaterEqual(len(res["introduce"]["always"]), 3)
        self.assertGreaterEqual(len(res["introduce"]["live"]), 4)
        code, out, _ = self.connect("--json")
        res = json.loads(out)
        self.assertFalse(res["first_connection"])
        self.assertNotIn("introduce", res)

    def test_intro_command_any_time(self):
        code, out, _ = self.run_cli("intro")
        self.assertEqual(code, 0)
        self.assertIn("text you did not copy", out)
        code, out, _ = self.run_cli("--json", "intro")
        self.assertIn("how", json.loads(out))


if __name__ == "__main__":
    unittest.main()
