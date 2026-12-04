"""Tests for tools/cvlive/probe.py (the probe generator, the switch file and the dump parser)."""
import json
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "tools"))
sys.path.insert(0, str(KIT / "tests"))

from cvlive import probe  # noqa: E402
from cvlive.workspace import Workspace  # noqa: E402
from live_fake import FakeDatabase, make_row  # noqa: E402

HARNESS = KIT / "tests" / "live_probe_harness.js"
NAMES = ["CABNO", "DX", "DZ", "EDGE", "MY_PARAM", "NOTE_TXT", "WALL_P", "ROOM_P", "JOB_P"]
HEBREW = "\u05e9\u05dc\u05d5\u05dd"


def hand_report():
    core = lambda *a: "|".join(a)  # noqa: E731
    pad = lambda *a: core(*(list(a) + [""] * (16 - len(a))))  # noqa: E731
    return "\r\n".join([
        "#cvk-dump 1|written=2026-12-04T10:00:00.000Z|armed=1798000000000|runs=2|cabinets=1|cut=",
        "H|1|" + pad("4", "5", "Front Face"),
        "HP|1|WALL_P|0|w1",
        "H|2|" + pad("3", "4", "WALL", "", "", "", "", "", "", "3000"),
        "HP|2|WALL_P|1|w1",
        "O|0|" + pad("1", "1", "JOB"),
        "O|3|" + pad("1001", "10", "B1"),
        "K|1001|1|55|2|deep detail cut after 2 of 3 objects",
        "T|1001|0|" + pad("1001", "10", "B1", "BASE", "Basic", "Base 1", "100", "0", "0", "600", "560", "720"),
        "T|1001|1|" + pad("1101", "20", "Case"),
        "T|1001|2|" + pad("1201", "21", "Left\\pSide"),
        "P|1001|MY_PARAM|1|a\\pb \\u05e9\\u05dc\\u05d5\\u05dd \\\\ end",
        "P|1001|WALL_P|0|w1",
        "P|1001|UNSURE|?|x",
        "P|1001|EMPTY|0|",
        "Q|1001|2|EDGE|special",
    ]) + "\r\n"


class BuildProbeTests(unittest.TestCase):
    def test_ascii_and_no_clipboard(self):
        code = probe.build_probe(NAMES, "C:\\x\\dump.txt", "C:\\x\\armed.txt")
        code.encode("ascii")
        self.assertNotIn("lipboard", code)
        self.assertNotIn("@@", code)
        self.assertIn("MY_PARAM", code)
        self.assertNotIn("SetParameter", code)
        self.assertNotIn("CreateChild", code)
        self.assertNotIn("Alert", code)

    def test_clipboard_only_when_asked(self):
        code = probe.build_probe(NAMES, "d", "s", clipboard=True)
        self.assertIn("_cvSystem.CopyToClipboard(txt)", code)
        code.encode("ascii")

    def test_expiry_and_switch_checks_come_first(self):
        code = probe.build_probe(NAMES, "d.txt", "s.txt", expiry_ms=123456)
        body = [l for l in code.splitlines() if l.strip() and not l.lstrip().startswith("//")]
        self.assertEqual(body[0], "var __cvkExp = 123456;")      # the time limit, no file needed
        self.assertIn("Date.now() > __cvkExp", body[1])
        self.assertEqual(body[2].strip(), "return;")
        # nothing reads the job or writes a file before the switch file says go
        gate = code.split("try { __cvkRun(")[0]
        self.assertIn("Exists(", gate)
        for word in ("FormatText", "_this", "GetChildren", "WriteAllText", "AppendAllText", "lipboard"):
            self.assertNotIn(word, gate)

    def test_no_long_lines_even_with_many_names(self):
        # the program's script editor breaks lines over 2047 characters, which cuts a string in two
        many = ["U_NAME_%04d" % i for i in range(3000)]
        code = probe.build_probe(many, "C:\\work\\d.txt", "C:\\work\\s.txt", level="deep",
                                 clipboard=True, trace=True)
        self.assertLessEqual(max(len(l) for l in code.splitlines()), 400)
        self.assertIn("U_NAME_2999", code)

    def test_trace_is_off_unless_asked(self):
        self.assertNotIn("cvk_probe_trace", probe.build_probe(NAMES, "d.txt", "s.txt"))
        traced = probe.build_probe(NAMES, "d.txt", "s.txt", trace=True)
        self.assertIn("cvk_probe_trace", traced)
        traced.encode("ascii")

    def test_path_escaping(self):
        sw = "C:\\Users\\\u05d1\u05d5\u05e8\u05d9\u05e1\\live\\armed.txt"
        code = probe.build_probe(NAMES, "C:\\a\\\"q\"\\dump.txt", sw)
        code.encode("ascii")
        self.assertIn('"C:\\\\Users\\\\\\u05d1\\u05d5\\u05e8\\u05d9\\u05e1\\\\live\\\\armed.txt"', code)
        self.assertIn('"C:\\\\a\\\\\\"q\\"\\\\dump.txt"', code)
        self.assertEqual(probe.js_string("\U0001F600"), '"\\ud83d\\ude00"')

    def test_levels(self):
        self.assertIn("var DEEP = false;", probe.build_probe(NAMES, "d", "s"))
        self.assertIn("var DEEP = true;", probe.build_probe(NAMES, "d", "s", level="deep"))
        with self.assertRaises(ValueError):
            probe.build_probe(NAMES, "d", "s", level="other")

    def test_names_are_filtered_to_identifiers(self):
        code = probe.build_probe(["OK_1", 'bad"name', "a|b", "_M:DBE"], "d", "s")
        self.assertIn('"OK_1"', code)
        self.assertNotIn("bad", code)


class CollectNamesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        (self.tmp / "system_parameters.json").write_text(
            json.dumps({"items": [{"name": "DX"}, {"name": "_CB:nnn"}, {"name": "_FACEWP"}]}), encoding="utf-8")
        (self.tmp / "material_parameters.json").write_text(
            json.dumps({"items": [{"name": "MATID"}]}), encoding="utf-8")

    def test_kit_names_and_user_code(self):
        js = ("var w = _this.GetParameterValue('MY_WIDTH');\n_this.SetParameter(\"NOTE_TXT\", 'x', VAL_TEXT);\n"
              "if (_this.HasParameter('FLAG_A')) {}\n_this.Evaluate('Cab.Face.ZED@2');\n_this.DX = 5;\n")
        m = "; comment HIDDEN = 1\nPAR_ONE = 5\nPAR_TWO<int> = 3\nIf PAR_ONE == 3 Then\nEnd If\n"
        names = probe.collect_names(self.tmp, [js, m])
        for n in ("DX", "_FACEWP", "MATID", "MY_WIDTH", "NOTE_TXT", "FLAG_A", "ZED", "PAR_ONE", "PAR_TWO"):
            self.assertIn(n, names)
        self.assertNotIn("_CB:nnn", names)
        self.assertNotIn("HIDDEN", names)
        self.assertEqual(names, sorted(set(names)))

    def test_extra_names_must_be_identifiers(self):
        names = probe.collect_names(self.tmp, [], extra=["U_TEST_GAP", "bad name", "a|b", "9x", "DX", ""])
        self.assertIn("U_TEST_GAP", names)
        self.assertEqual(names.count("DX"), 1)
        for bad in ("bad name", "a|b", "9x", ""):
            self.assertNotIn(bad, names)
        self.assertEqual(names, sorted(set(names)))

    def test_real_kit_data(self):
        names = probe.collect_names(KIT / "data", [])
        self.assertIn("CABNO", names)
        self.assertGreater(len(names), 500)

    def test_missing_data_dir(self):
        self.assertEqual(probe.collect_names(self.tmp / "nope", ["A_B = 1"]), ["A_B"])


class SwitchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.ws = Workspace(self.tmp / "live")

    def test_arm_disarm(self):
        before = int(time.time() * 1000)
        probe.arm(self.ws, minutes=10)
        lines = self.ws.switch_path.read_text(encoding="ascii").splitlines()
        self.assertEqual(len(lines), 1)
        exp = int(lines[0])
        self.assertTrue(before + 9 * 60000 < exp <= int(time.time() * 1000) + 10 * 60000)
        probe.disarm(self.ws)
        self.assertFalse(self.ws.switch_path.exists())
        probe.disarm(self.ws)   # no error when missing


class ParseDumpTests(unittest.TestCase):
    def check(self, d):
        self.assertEqual(d["header"]["version"], 1)
        self.assertEqual(d["header"]["runs"], 2)
        self.assertEqual([c["level"] for c in d["chain"]], [1, 2])
        self.assertEqual(d["chain"][0]["name"], "Front Face")
        self.assertEqual(d["chain"][1]["dx"], "3000")
        self.assertEqual(d["chain"][0]["local"], [])
        self.assertEqual(d["chain"][1]["local"], ["WALL_P"])
        self.assertEqual([o["depth"] for o in d["overview"]], [0, 3])
        cab = d["cabinets"]["1001"]
        self.assertEqual(cab["line"]["name"], "B1")
        self.assertEqual(cab["line"]["cabno"], "1")
        self.assertEqual(cab["line"]["dx"], "600")
        self.assertEqual([t["depth"] for t in cab["tree"]], [0, 1, 2])
        self.assertEqual(cab["tree"][2]["name"], "Left|Side")
        self.assertEqual(cab["params"]["MY_PARAM"], "a|b " + HEBREW + " \\ end")
        self.assertEqual(cab["params"]["EMPTY"], "")
        self.assertEqual(cab["local"], ["MY_PARAM"])
        self.assertEqual(cab["unknown_local"], ["UNSURE"])
        self.assertEqual(cab["deep"], {2: {"EDGE": "special"}})
        self.assertIn("deep detail cut", cab["cut"])
        self.assertTrue(any("deep detail cut" in n for n in d["notes"]))

    def test_crlf(self):
        self.check(probe.parse_dump(hand_report()))

    def test_lf(self):
        self.check(probe.parse_dump(hand_report().replace("\r\n", "\n")))

    def test_lost_trailing_spaces_and_noise(self):
        text = hand_report().replace("\r\n", "\n")
        # chat noise around the report, indentation, and the last field of a line cut short
        text = "Here is the dump:\n```\n" + "\n".join("  " + l + "   " for l in text.splitlines()) + "\n```\nthanks\n"
        text = text.replace("|Q|", "|Q|")
        self.check(probe.parse_dump(text))
        short = probe.parse_dump("#cvk-dump 1|runs=1\nT|7|0|7|10|X\nP|7|A|1")
        self.assertEqual(short["cabinets"]["7"]["tree"][0]["dx"], "")
        self.assertEqual(short["cabinets"]["7"]["params"]["A"], "")

    def test_format_dump(self):
        d = probe.parse_dump(hand_report())
        text = probe.format_dump(d)
        for s in ("B1", "Front Face", "MY_PARAM", "Job overview", "NOTE:"):
            self.assertIn(s, text)
        one = probe.format_dump(d, cab="1")
        self.assertIn("Cabinet no. 1", one)
        self.assertNotIn("Job overview", one)
        self.assertIn("not in this dump", probe.format_dump(d, cab="99"))


class CommandTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.ws = Workspace(self.tmp / "live")
        self.db = FakeDatabase([
            make_row(1, 1, "Mine", "MY_FLAG = 1\r\n"),
            make_row(2, 2, "Off", "OFF_FLAG = 1\r\n", disabled=True),
            make_row(3, 3, "Js", "_this.SetParameter('JS_FLAG', 1);", macro_type=1, apply_type=1),
        ])

    def test_probe_on_creates_then_updates(self):
        res = probe.cmd_probe_on(self.ws, self.db, level="deep", minutes=5)
        self.assertEqual(res["action"], "created")
        row = self.db.get_script(res["id"])
        self.assertEqual(row["name"], probe.PROBE_NAME)
        self.assertEqual((row["macro_type"], row["apply_condition"]), (1, "CAB"))
        self.assertIn("MY_FLAG", row["code"])
        self.assertIn("JS_FLAG", row["code"])
        self.assertNotIn("OFF_FLAG", row["code"])
        self.assertIn("var DEEP = true;", row["code"])
        self.assertNotIn("lipboard", row["code"])
        row["code"].encode("ascii")
        self.assertTrue(self.ws.switch_path.exists())
        entry = self.ws.created(res["id"])
        self.assertEqual((entry["kind"], entry["status"], entry["rguid"]), ("probe", "on", row["rguid"]))
        self.assertIn("User Created Standards", res["next_steps"])
        # second run: updates the same row, never inserts a second probe
        probe.cmd_probe_off(self.ws, self.db)
        res2 = probe.cmd_probe_on(self.ws, self.db)
        self.assertEqual(res2["action"], "updated")
        self.assertEqual(res2["id"], res["id"])
        self.assertEqual(len(self.db.rows), 4)
        row = self.db.get_script(res["id"])
        self.assertFalse(row["disabled"])
        self.assertIn("var DEEP = false;", row["code"])
        self.assertEqual(self.ws.created(res["id"])["status"], "on")

    def test_probe_on_skips_its_own_code_when_collecting(self):
        res = probe.cmd_probe_on(self.ws, self.db)
        res2 = probe.cmd_probe_on(self.ws, self.db)
        self.assertEqual(res["scripts_read"], res2["scripts_read"])

    def test_dry_run_changes_nothing(self):
        res = probe.cmd_probe_on(self.ws, self.db, dry_run=True)
        self.assertEqual(res["action"], "created")
        self.assertEqual(len(self.db.rows), 3)
        self.assertFalse(self.ws.switch_path.exists())
        self.assertEqual(self.ws.ledger()["created"], [])

    def test_probe_off_disarms_before_writing(self):
        probe.cmd_probe_on(self.ws, self.db)
        seen = []
        orig_code, orig_dis = self.db.set_code, self.db.set_disabled

        def set_code(*a, **k):
            seen.append(("set_code", self.ws.switch_path.exists()))
            return orig_code(*a, **k)

        def set_disabled(*a, **k):
            seen.append(("set_disabled", self.ws.switch_path.exists()))
            return orig_dis(*a, **k)
        self.db.set_code, self.db.set_disabled = set_code, set_disabled
        res = probe.cmd_probe_off(self.ws, self.db)
        self.assertEqual(seen, [("set_code", False), ("set_disabled", False)])
        pid = res["probes"][0]["id"]
        row = self.db.get_script(pid)
        self.assertEqual(row["code"], probe.PROBE_OFF_CODE)
        self.assertTrue(row["disabled"])
        self.assertEqual(self.ws.created(pid)["status"], "off")
        probe.cmd_probe_off(self.ws, self.db)   # twice is harmless
        self.assertEqual(self.db.get_script(1)["code"], "MY_FLAG = 1\r\n")   # originals untouched

    def test_probe_off_without_probe(self):
        res = probe.cmd_probe_off(self.ws, self.db)
        self.assertEqual(res["probes"], [])
        self.assertEqual(self.db.writes, [])

    def test_probe_make(self):
        out = self.tmp / "out" / "probe.js"
        res = probe.cmd_probe_make(self.ws, KIT / "data", ["X_FLAG = 1"], out, clipboard=True)
        text = out.read_text(encoding="ascii")
        self.assertIn("_cvSystem.CopyToClipboard", text)
        self.assertIn("X_FLAG", text)
        self.assertTrue(self.ws.switch_path.exists())
        self.assertGreater(len(res["steps"]), 4)
        self.assertTrue(any("Modify" in s and "JavaScript" in s for s in res["steps"]))
        self.assertTrue(any("switch" in s for s in res["steps"]))
        res = probe.cmd_probe_make(self.ws, KIT / "data", [], out)      # the default: no clipboard
        self.assertNotIn("lipboard", out.read_text(encoding="ascii"))

    def test_grab_file_and_path(self):
        self.ws.ensure()
        with self.assertRaises(probe.ProbeError):
            probe.cmd_grab(self.ws)
        self.ws.dump_path.write_text(hand_report(), encoding="utf-8")
        res = probe.cmd_grab(self.ws)
        self.assertEqual(res["cabinets"], 1)
        self.assertEqual(res["objects"], 2 + 2 + 3)
        self.assertTrue(res["cut_notes"])
        self.assertTrue(Path(res["saved"]).is_file())
        self.assertEqual(probe.latest_dump(self.ws)["cabinets"]["1001"]["line"]["name"], "B1")
        other = self.tmp / "pasted.txt"
        other.write_bytes(b"\xef\xbb\xbf" + hand_report().replace("\r\n", "\n").encode("utf-8"))
        self.assertEqual(probe.cmd_grab(self.ws, str(other))["cabinets"], 1)
        other.write_text("not a dump", encoding="utf-8")
        with self.assertRaises(probe.ProbeError):
            probe.cmd_grab(self.ws, str(other))


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class NodeRunTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.ws = Workspace(self.tmp / ("live " + HEBREW)).ensure()

    def run_probe(self, level="tree", clipboard=False, mode="normal"):
        code = probe.build_probe(NAMES, str(self.ws.dump_path), str(self.ws.switch_path),
                                 level=level, clipboard=clipboard)
        js = self.tmp / "probe.js"
        js.write_text(code, encoding="ascii", newline="")
        p = subprocess.run(["node", str(HARNESS), str(js), mode], capture_output=True, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr.decode("utf-8", "replace"))
        out = json.loads(p.stdout.decode("utf-8"))
        self.assertEqual(out["errors"], [])
        return out

    def test_two_cabinets(self):
        probe.arm(self.ws, 5)
        out = self.run_probe()
        self.assertEqual(out["clip"], [])
        text = self.ws.dump_path.read_text(encoding="ascii")
        self.assertTrue(text.startswith("#cvk-dump 1"))
        d = probe.parse_dump(text)
        self.assertEqual(d["header"]["runs"], 2)
        self.assertEqual(sorted(d["cabinets"]), ["1001", "1002"])
        c1, c2 = d["cabinets"]["1001"], d["cabinets"]["1002"]
        self.assertEqual(c1["line"]["name"], "B1")
        self.assertEqual(c1["line"]["cabno"], "1")
        self.assertEqual(c2["line"]["cabno"], "2")
        self.assertEqual([t["name"] for t in c1["tree"]], ["B1", "Case", "Left Side", "Right Side", "Face"])
        self.assertEqual([t["depth"] for t in c1["tree"]], [0, 1, 2, 2, 1])
        self.assertEqual(c1["params"]["MY_PARAM"], "p1")
        self.assertEqual(c2["params"]["MY_PARAM"], "p2")
        self.assertEqual(c1["params"]["NOTE_TXT"], "a|b " + HEBREW + " \\ end")
        self.assertEqual(c1["params"]["WALL_P"], "w1")
        self.assertEqual(c1["params"]["JOB_P"], "j1")
        self.assertIn("MY_PARAM", c1["local"])
        self.assertIn("DX", c1["local"])
        for inherited in ("WALL_P", "ROOM_P", "JOB_P"):
            self.assertNotIn(inherited, c1["local"])
        self.assertNotIn("EDGE", c1["params"])
        self.assertEqual(c1["deep"], {})
        self.assertEqual(c1["cut"], "")
        self.assertEqual([c["name"] for c in d["chain"]], ["Front Face", "WALL", "ROOM", "JOB"])
        self.assertEqual([c["level"] for c in d["chain"]], [1, 2, 3, 4])
        self.assertEqual(d["chain"][1]["params"]["WALL_P"], "w1")
        self.assertIn("WALL_P", d["chain"][1]["local"])
        self.assertNotIn("JOB_P", d["chain"][2]["local"])
        self.assertIn("JOB_P", d["chain"][3]["local"])
        names = [(o["depth"], o["name"]) for o in d["overview"]]
        self.assertEqual(names, [(0, "JOB"), (1, "ROOM"), (2, "WALL"), (3, "Front Face"), (4, "B1"), (4, "B2")])
        self.assertEqual(d["notes"], [])
        self.assertIn("B1", probe.format_dump(d))

    def test_deep_level_lists_only_what_differs(self):
        probe.arm(self.ws, 5)
        self.run_probe(level="deep")
        d = probe.parse_dump(self.ws.dump_path.read_text(encoding="ascii"))
        c1 = d["cabinets"]["1001"]
        # Left Side (2) and Right Side (3) differ from the Case in DX; only Right Side has EDGE
        self.assertEqual(c1["deep"][2], {"DX": "18"})
        self.assertEqual(c1["deep"][3], {"DX": "18", "EDGE": "special"})
        self.assertEqual(sorted(c1["deep"]), [2, 3])

    def test_clipboard_flag(self):
        probe.arm(self.ws, 5)
        out = self.run_probe(clipboard=True)
        self.assertEqual(len(out["clip"]), 2)
        self.assertEqual(out["clip"][-1].replace("\r\n", "\n"),
                         self.ws.dump_path.read_text(encoding="ascii").replace("\r\n", "\n"))

    def test_fallback_when_write_all_text_fails(self):
        probe.arm(self.ws, 5)
        self.run_probe(mode="nowrite")
        d = probe.parse_dump(self.ws.dump_path.read_text(encoding="ascii"))
        self.assertEqual(sorted(d["cabinets"]), ["1001", "1002"])

    def test_no_switch_file_writes_nothing(self):
        out = self.run_probe(clipboard=True)
        self.assertFalse(self.ws.dump_path.exists())
        self.assertEqual(out["clip"], [])

    def test_expired_switch_writes_nothing(self):
        self.ws.switch_path.write_text("%d\n" % (int(time.time() * 1000) - 1000), encoding="ascii")
        out = self.run_probe(clipboard=True)
        self.assertFalse(self.ws.dump_path.exists())
        self.assertEqual(out["clip"], [])

    def test_unreadable_switch_writes_nothing(self):
        self.ws.switch_path.write_text("garbage", encoding="ascii")
        out = self.run_probe(clipboard=True)
        self.assertFalse(self.ws.dump_path.exists())
        self.assertEqual(out["clip"], [])
        self.ws.switch_path.unlink()
        self.ws.switch_path.mkdir()   # a folder: reading it throws
        out = self.run_probe(clipboard=True)
        self.assertFalse(self.ws.dump_path.exists())
        self.assertEqual(out["clip"], [])

    def test_disarm_stops_a_probe_in_memory(self):
        probe.arm(self.ws, 5)
        self.run_probe()
        self.assertTrue(self.ws.dump_path.exists())
        self.ws.dump_path.unlink()
        probe.disarm(self.ws)
        self.run_probe()
        self.assertFalse(self.ws.dump_path.exists())


if __name__ == "__main__":
    unittest.main()
