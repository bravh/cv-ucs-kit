"""Tests for tools/cvlive/inventory.py (the system inventory), with the in-memory database."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "tools"))
sys.path.insert(0, str(KIT / "tests"))

from cvlive import inventory  # noqa: E402
from cvlive.workspace import Workspace  # noqa: E402
from live_fake import FakeDatabase  # noqa: E402

DATA = KIT / "data"
HEB = "דלת"          # a short generic Hebrew word


def prow(name, uses=5, owners=3, type_id=1, values=2, top="10", top_uses=3):
    return {"name": name, "uses": uses, "owners": owners, "type_id": type_id, "values": values,
            "top_value": top, "top_uses": top_uses}


def make_system():
    return {
        "counts": [{"table": "Assembly", "rows": 3}, {"table": "UCS", "rows": 190}],
        "param_types": [{"id": 1, "name": "Measurement"}, {"id": 8, "name": "Text"}],
        "catalogs": [{"id": 1, "name": "Demo catalog", "ordinal": 0, "cabinets": 2}],
        "cabinet_params": [prow("TOEH", uses=9, top="1|DEMO_EXPR"), prow("U_TEST_GAP", uses=7, type_id=8,
                                                                      top="1|100mm"),
                           prow("U_HEB", uses=2, type_id=8, top="<lst:1>" + HEB + "=1|b=2")],
        "part_params": [prow("U_TEST_GAP", uses=3), prow("U-DASH", uses=1)],
        "operation_params": [], "material_params": [prow("MATID", uses=4)], "schedule_params": [],
        "construction_params": [prow("U_CONS", uses=2)],
        "material_types": [{"type": "Banding", "materials": 3}],
        "cabinets": [{"id": 1, "catalog_id": 1, "name": "Base 2 door", "description": "Floor unit"},
                     {"id": 2, "catalog_id": 1, "name": "Wall 1 door", "description": ""}],
        "materials": [{"id": 5, "type": "Banding", "name": "White edge", "description": "base color"}],
        "schedules": [{"id": 6, "name": "Birch schedule", "description": ""}],
        "constructions": [{"id": 7, "name": "Toe 7", "description": "plinth"}],
        "connections": [{"id": 8, "name": "Dado", "description": ""}],
        "param_uses": [
            {"level": "cabinet", "owner_id": 1, "owner": "Base 2 door", "cabinet": "Base 2 door",
             "catalog": "Demo catalog", "type_id": 8, "value": "1|100mm", "name": "U_TEST_GAP"},
            {"level": "cabinet", "owner_id": 2, "owner": "Wall 1 door", "cabinet": "Wall 1 door",
             "catalog": "Demo catalog", "type_id": 8, "value": "1|100mm", "name": "U_TEST_GAP"},
            {"level": "part", "owner_id": 9, "owner": "Left side", "cabinet": "Base 2 door",
             "catalog": "Demo catalog", "type_id": 8, "value": "5", "name": "U_TEST_GAP"},
        ],
    }


class InventoryCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ws = Workspace(self.tmp.name)
        self.db = FakeDatabase(server="localhost\\NAME")
        self.db.system = make_system()

    def row(self, snap, level, name):
        return [r for r in snap[level + "_params"] if r["name"] == name][0]


class TakeTests(InventoryCase):
    def test_snapshot_is_saved_and_reloaded(self):
        self.assertIsNone(inventory.load(self.ws))
        snap = inventory.take(self.ws, self.db, DATA)
        self.assertEqual(inventory.snapshot_path(self.ws), Path(self.tmp.name) / "system" / "system.json")
        self.assertTrue(inventory.snapshot_path(self.ws).exists())
        again = inventory.load(self.ws)
        self.assertEqual(again, json.loads(json.dumps(snap)))
        self.assertEqual((again["version"], again["server"], again["database"]),
                         (1, "localhost\\NAME", "CVData"))
        self.assertEqual(again["unavailable"], {})
        self.assertNotIn("param_uses", again)
        for kind in inventory.SNAPSHOT_KINDS:
            self.assertIn(kind, again)

    def test_known_and_own_names(self):
        snap = inventory.take(self.ws, self.db, DATA)
        toeh = self.row(snap, "cabinet", "TOEH")
        self.assertTrue(toeh["known"])
        self.assertTrue(toeh["about"])
        self.assertLessEqual(len(toeh["about"]), 120)
        self.assertNotIn("used_in_scripts", toeh)
        own = self.row(snap, "cabinet", "U_TEST_GAP")
        self.assertFalse(own["known"])
        self.assertNotIn("about", own)
        self.assertEqual(own["used_in_scripts"], [])
        self.assertEqual(own["type"], "Text")
        self.assertEqual(toeh["type"], "Measurement")

    def test_alias_counts_as_known(self):
        names = inventory.kit_names(DATA)
        alias = None
        for fname in ("system_parameters.json", "material_parameters.json"):
            for item in json.loads((DATA / fname).read_text(encoding="utf-8"))["items"]:
                if item.get("aliases"):
                    alias = item["aliases"][0]
                    break
            if alias:
                break
        self.assertIsNotNone(alias, "the kit data should have at least one alias")
        self.assertIn(alias.upper(), names)
        self.db.system["cabinet_params"] = [prow(alias.lower())]
        snap = inventory.take(self.ws, self.db, DATA)
        self.assertTrue(snap["cabinet_params"][0]["known"])

    def test_used_in_scripts_from_the_exported_index(self):
        sdir = Path(self.ws.scripts_dir)
        sdir.mkdir(parents=True)
        (sdir / "10.ucs").write_text("U_TEST_GAP = 5\r\nDX = 1\r\n", encoding="utf-8")
        (sdir / "11.ucs").write_text("var a = U_TEST_GAP_2;\n", encoding="utf-8")   # not a whole word
        (sdir / "12.ucs").write_text("x = u_test_gap + 1\n", encoding="utf-8")
        (sdir / "index.json").write_text(json.dumps([{"id": 10, "file": "10.ucs"}, {"id": 11, "file": "11.ucs"},
                                                     {"id": 12, "file": "12.ucs"}, {"id": 13, "file": "gone.ucs"}]),
                                         encoding="utf-8")
        snap = inventory.take(self.ws, self.db, DATA)
        self.assertEqual(self.row(snap, "cabinet", "U_TEST_GAP")["used_in_scripts"], [10, 12])
        self.assertEqual(self.row(snap, "part", "U-DASH")["used_in_scripts"], [])

    def test_a_broken_kind_does_not_stop_the_others(self):
        self.db.system_broken = {"schedule_params", "constructions"}
        snap = inventory.take(self.ws, self.db, DATA)
        self.assertEqual(set(snap["unavailable"]), {"schedule_params", "constructions"})
        self.assertEqual(snap["schedule_params"], [])
        self.assertEqual(snap["constructions"], [])
        self.assertEqual(len(snap["cabinet_params"]), 3)
        self.assertEqual(len(snap["cabinets"]), 2)
        res = inventory.summary(snap)
        self.assertIn("schedule_params", res["unavailable"])
        self.assertIn("schedule_params", inventory.format_summary(res))

    def test_other_errors_are_not_swallowed(self):
        def boom(kind, name=None, limit=200):
            raise ValueError("bug")
        self.db.system_rows = boom
        with self.assertRaises(ValueError):
            inventory.take(self.ws, self.db, DATA)

    def test_value_with_pipe_and_hebrew_survive_the_round_trip(self):
        snap = inventory.take(self.ws, self.db, DATA)
        self.assertEqual(self.row(snap, "cabinet", "U_TEST_GAP")["top_value"], "1|100mm")
        saved = inventory.load(self.ws)
        self.assertEqual(self.row(saved, "cabinet", "U_HEB")["top_value"], "<lst:1>" + HEB + "=1|b=2")
        raw = inventory.snapshot_path(self.ws).read_text(encoding="utf-8")
        self.assertIn(HEB, raw)


class LookupTests(InventoryCase):
    def setUp(self):
        super().setUp()
        self.snap = inventory.take(self.ws, self.db, DATA)

    def test_summary(self):
        res = inventory.summary(self.snap)
        self.assertTrue(res["ok"])
        self.assertEqual(res["counts"], {"Assembly": 3, "UCS": 190})
        self.assertEqual(res["parameters"]["cabinet"], {"names": 3, "known": 1, "own": 2})
        self.assertEqual(res["parameters"]["operation"], {"names": 0, "known": 0, "own": 0})
        names = [r["name"] for r in res["own_parameters"]["cabinet"]]
        self.assertEqual(names, ["U_TEST_GAP", "U_HEB"])            # most used first, TOEH is known
        self.assertEqual(set(res["own_parameters"]["cabinet"][0]),
                         {"name", "uses", "owners", "type", "top_value", "used_in_scripts"})
        self.assertTrue(res["next"])
        text = inventory.format_summary(res)
        self.assertIn("Demo catalog", text)
        self.assertIn("U_TEST_GAP", text)
        self.assertLessEqual(max(len(l) for l in text.splitlines()), 110)

    def test_summary_keeps_only_25_own_rows(self):
        self.snap["part_params"] = [prow("U_N%02d" % i, uses=100 - i) for i in range(40)]
        res = inventory.summary(self.snap)
        self.assertEqual(len(res["own_parameters"]["part"]), 25)
        self.assertEqual(res["own_parameters"]["part"][0]["name"], "U_N00")

    def test_list_params_filters(self):
        own = inventory.list_params(self.snap)
        pairs = {(r["level"], r["name"]) for r in own}
        self.assertEqual(pairs, {("cabinet", "U_TEST_GAP"), ("cabinet", "U_HEB"), ("part", "U_TEST_GAP"),
                                 ("part", "U-DASH"), ("construction", "U_CONS")})
        everything = {(r["level"], r["name"]) for r in inventory.list_params(self.snap, own_only=False)}
        self.assertIn(("cabinet", "TOEH"), everything)
        self.assertIn(("material", "MATID"), everything)
        parts = inventory.list_params(self.snap, level="part")
        self.assertEqual({r["level"] for r in parts}, {"part"})
        gap = inventory.list_params(self.snap, words=["test", "GAP"])
        self.assertEqual({(r["level"], r["name"]) for r in gap}, {("cabinet", "U_TEST_GAP"), ("part", "U_TEST_GAP")})
        self.assertEqual(inventory.list_params(self.snap, words=["nothing_like_this"]), [])
        self.assertEqual(inventory.list_params(self.snap, level="cabinet", own_only=False, words=["toe"])[0]["name"],
                         "TOEH")

    def test_find_names(self):
        res = inventory.find_names(self.snap, ["BASE"])
        kinds = {(r["kind"], r["name"]) for r in res}
        self.assertEqual(kinds, {("cabinet", "Base 2 door"), ("material", "White edge")})   # description counts
        cab = [r for r in res if r["kind"] == "cabinet"][0]
        self.assertEqual((cab["id"], cab["catalog"], cab["description"]), (1, "Demo catalog", "Floor unit"))
        self.assertEqual([r["kind"] for r in inventory.find_names(self.snap, ["demo"])], ["catalog"])
        self.assertEqual([r["name"] for r in inventory.find_names(self.snap, ["dado"])], ["Dado"])
        self.assertEqual(inventory.find_names(self.snap, ["base", "wall"]), [])

    def test_param_detail(self):
        res = inventory.param_detail(self.ws, self.db, self.snap, "U_TEST_GAP", DATA)
        self.assertTrue(res["ok"])
        self.assertFalse(res["known"])
        self.assertIsNone(res["about"])
        self.assertEqual(set(res["levels"]), {"cabinet", "part"})
        self.assertEqual(len(res["uses"]), 3)
        self.assertEqual(res["values"]["cabinet"], [["1|100mm", 2]])
        self.assertEqual(res["values"]["part"], [["5", 1]])
        self.assertEqual(res["used_in_scripts"], [])
        kit = inventory.param_detail(self.ws, self.db, self.snap, "toeh", DATA)
        self.assertTrue(kit["known"])
        self.assertTrue(kit["about"])
        self.assertEqual(kit["uses"], [])

    def test_param_detail_of_nothing(self):
        with self.assertRaises(LookupError) as cm:
            inventory.param_detail(self.ws, self.db, self.snap, "NOPE_NOWHERE", DATA)
        self.assertIn("no parameter named NOPE_NOWHERE", str(cm.exception))

    def test_probe_names(self):
        names = inventory.probe_names(self.ws)
        self.assertIn("U_TEST_GAP", names)
        self.assertIn("MATID", names)
        self.assertNotIn("U-DASH", names)
        self.assertEqual(names, sorted(set(names)))
        self.db.system["cabinet_params"] = [prow("X" * 70), prow("9bad"), prow("good_1")]
        inventory.take(self.ws, self.db, DATA)
        again = inventory.probe_names(self.ws)
        self.assertIn("good_1", again)
        self.assertNotIn("9bad", again)
        self.assertNotIn("X" * 70, again)

    def test_probe_names_without_a_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(inventory.probe_names(Workspace(d)), [])


if __name__ == "__main__":
    unittest.main()
