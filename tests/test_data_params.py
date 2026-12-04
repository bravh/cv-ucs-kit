"""Tests for data/system_parameters.json, material_parameters.json, part_names.json."""
import json
import pathlib
import unittest

KIT = pathlib.Path(__file__).resolve().parent.parent
DATA = KIT / "data"


def load(name):
    with open(DATA / name, encoding="utf-8") as fh:
        return json.load(fh)


class SystemParameters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load("system_parameters.json")
        cls.items = cls.doc["items"]
        cls.by = {i["name"]: i for i in cls.items}

    def test_envelope(self):
        for key in ("source", "generated", "count", "items"):
            self.assertIn(key, self.doc)
        self.assertEqual(self.doc["count"], len(self.items))

    def test_count(self):
        self.assertGreaterEqual(len(self.items), 640)

    def test_bd(self):
        bd = self.by["_BD"]
        self.assertIn("depth of a base cabinet", bd["description"])
        self.assertIn("Room", bd["applies_to"])

    def test_spaces_removed(self):
        self.assertIn("_BD_BIESSEDOOR", self.by)
        self.assertIn("DZ", self.by)
        for name in self.by:
            self.assertNotIn(" ", name)

    def test_alias(self):
        self.assertIn("_BDPRF", self.by["_BEADPRF"]["aliases"])

    def test_no_empty_name_or_description(self):
        for i in self.items:
            self.assertTrue(i["name"], i)
            self.assertTrue(i["description"], i["name"])

    def test_no_duplicates(self):
        names = [i["name"] for i in self.items]
        self.assertEqual(len(names), len(set(names)))

    def test_schema_fields(self):
        keys = {"name", "aliases", "description", "type", "valid_range",
                "applies_to", "values", "visibility", "section", "kind"}
        for i in self.items:
            self.assertEqual(set(i), keys, i["name"])
            self.assertEqual(i["kind"], "system")
            self.assertIsInstance(i["aliases"], list)


class MaterialParameters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load("material_parameters.json")
        cls.items = cls.doc["items"]

    def test_envelope(self):
        self.assertEqual(self.doc["count"], len(self.items))

    def test_sections(self):
        sections = {i["section"] for i in self.items}
        self.assertGreaterEqual(len(sections), 20)
        self.assertNotIn("", sections)

    def test_items(self):
        for i in self.items:
            self.assertTrue(i["name"])
            self.assertEqual(i["kind"], "material")
            self.assertTrue(i["description"], i["name"])
        names = {i["name"] for i in self.items}
        for n in ("DZ", "CNCCC", "_FLPLUNGEDEPTH", "_PREASM", "MNTPLTSTL"):
            self.assertIn(n, names)

    def test_no_duplicate_within_section(self):
        seen = set()
        for i in self.items:
            key = (i["section"], i["name"])
            self.assertNotIn(key, seen)
            seen.add(key)


class PartNames(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load("part_names.json")
        cls.items = cls.doc["items"]
        cls.by = {i["code"]: i for i in cls.items}

    def test_envelope(self):
        self.assertEqual(self.doc["count"], len(self.items))

    def test_known_parts(self):
        self.assertEqual(self.by["LU"]["display"], "Unfinished Left End")
        for code in ("S_CLOSETPANEL", "TO", "AS"):
            self.assertIn(code, self.by)
        for code in ("LU", "S_CLOSETPANEL", "TO", "AS"):
            self.assertTrue(self.by[code]["group"], code)

    def test_group_format(self):
        self.assertEqual(self.by["LU"]["group"], "Assembly > Case > Interior")

    def test_no_duplicates_no_empties(self):
        codes = [i["code"] for i in self.items]
        self.assertEqual(len(codes), len(set(codes)))
        for i in self.items:
            self.assertTrue(i["code"])
            self.assertTrue(i["display"])
            self.assertTrue(i["group"])


if __name__ == "__main__":
    unittest.main()
