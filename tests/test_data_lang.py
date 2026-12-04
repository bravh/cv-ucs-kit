"""Tests for data/ucs_m.json, data/js_api.json, data/enums.json."""
import json
import pathlib
import unittest

KIT = pathlib.Path(__file__).resolve().parent.parent
DATA = KIT / "data"


def load(name):
    with open(DATA / name, encoding="utf-8") as fh:
        return json.load(fh)


def lower_set(items):
    return {str(i).lower() for i in items}


class Envelope(unittest.TestCase):
    def test_envelopes(self):
        for name in ("ucs_m.json", "js_api.json", "enums.json"):
            raw = (DATA / name).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), name + " has a BOM")
            doc = json.loads(raw.decode("utf-8"))
            for key in ("source", "generated", "count"):
                self.assertIn(key, doc, name)
            self.assertEqual(doc["generated"], "2026-12-04")


class UcsM(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load("ucs_m.json")

    def test_count_matches(self):
        d = self.doc
        total = (len(d["value_types"]) + len(d["operators"]) + len(d["functions"])
                 + len(d["statements"]) + len(d["for_each_classes"])
                 + len(d["dim_classes"]) + len(d["keywords"]))
        self.assertEqual(d["count"], total)

    def test_value_types(self):
        tags = {v["tag"] for v in self.doc["value_types"]}
        for t in ("meas", "int", "bool", "text", "deg", "crncy", "style", "desc", "dec"):
            self.assertIn(t, tags)
        for v in self.doc["value_types"]:
            self.assertTrue(v["name"] and v["description"], v)

    def test_operators(self):
        syms = {o["symbol"] for o in self.doc["operators"]}
        for s in (":=", "==", "!=", "+=", "-=", "*=", "/=", "&", "|", "!", "%", "^", "="):
            self.assertIn(s, syms)
        for o in self.doc["operators"]:
            self.assertIn(o["kind"], ("arithmetic", "comparison", "logical", "assignment"))
            self.assertTrue(o["example"], o)

    def test_functions(self):
        names = lower_set(f["name"] for f in self.doc["functions"])
        for n in ("abs", "imp", "round", "sqrt", "trunc", "rprec", "pullscheduleid", "doorstyleid"):
            self.assertIn(n, names)
        for f in self.doc["functions"]:
            self.assertTrue(f["signature"] and f["description"], f)

    def test_statements(self):
        names = lower_set(s["name"] for s in self.doc["statements"])
        for n in ("for each", "if", "while", "dim", "public", "delete", "exit"):
            self.assertTrue(any(n in x for x in names), n)

    def test_for_each_classes(self):
        fe = lower_set(self.doc["for_each_classes"])
        self.assertTrue(fe)
        self.assertIn("assembly", fe)
        self.assertIn("part", fe)

    def test_dim_classes(self):
        dim = lower_set(self.doc["dim_classes"])
        for c in ("route", "hole", "dado", "pull", "hinge", "part", "hardware"):
            self.assertIn(c, dim)


class JsApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load("js_api.json")
        cls.objs = cls.doc["objects"]

    def test_objects_present(self):
        self.assertIn("Assembly", self.objs)
        self.assertIn("Shape", self.objs)

    def test_assembly_methods(self):
        names = {m["name"] for m in self.objs["Assembly"]["methods"]}
        for n in ("GetParameterValue", "SetParameter", "CreateChild", "GetParent",
                  "AddCAD", "RemoveCAD"):
            self.assertIn(n, names)

    def test_assembly_properties(self):
        names = {p["name"] for p in self.objs["Assembly"]["properties"]}
        for n in ("NAME", "DX", "DY", "DZ", "X", "Y", "Z", "AX", "AY", "AZ", "QTY", "VISIBLE"):
            self.assertIn(n, names)

    def test_shape(self):
        by = {m["name"]: m for m in self.objs["Shape"]["methods"]}
        self.assertIn("AddLine", by)
        self.assertIn("AddArcRad", by)
        self.assertTrue(by["AddArcRad"]["signature"].startswith(
            "AddArcRad(double x, double y, double radius"), by["AddArcRad"]["signature"])

    def test_helper_objects(self):
        for o in ("_cvSystem", "_cvMath", "_cvString"):
            self.assertIn(o, self.objs)

    def test_entry_shape_and_source(self):
        for oname, o in self.objs.items():
            self.assertTrue(o["description"], oname)
            for p in o["properties"]:
                self.assertEqual(set(p), {"name", "type", "description", "source"}, (oname, p))
                self.assertIn(p["source"], ("help", "probed"))
            for m in o["methods"]:
                self.assertEqual(set(m), {"name", "signature", "returns", "description", "source"},
                                 (oname, m))
                self.assertIn(m["source"], ("help", "probed"))
                self.assertTrue(m["signature"].startswith(m["name"] + "("), (oname, m))
        for g in self.doc["globals"]:
            self.assertEqual(set(g), {"name", "signature", "description", "source"}, g)
        gnames = {g["name"] for g in self.doc["globals"]}
        for n in ("alert", "Imperial", "Metric"):
            self.assertIn(n, gnames)

    def test_constants(self):
        consts = self.doc["constants"]
        groups = {c["group"] for c in consts}
        for g in ("VAL", "OBJ", "AXIS", "PARMOD"):
            self.assertIn(g, groups)
            self.assertTrue([c for c in consts if c["group"] == g and c["name"].startswith(g + "_")])
        names = [c["name"] for c in consts]
        self.assertEqual(len(names), len(set(names)), "duplicate constant names")
        by = {c["name"]: c for c in consts}
        self.assertEqual(by["AXIS_XY"]["value"], 1)
        self.assertEqual(by["VAL_MEASUREMENT"]["value"], 1)
        self.assertEqual(by["PARMOD_STYLE"]["value"], 3)
        for c in consts:
            self.assertEqual(set(c), {"name", "group", "value", "description", "source"}, c)
            self.assertIn(c["source"], ("help", "probed"))

    def test_counts(self):
        n = (sum(len(o["properties"]) + len(o["methods"]) for o in self.objs.values())
             + len(self.doc["globals"]) + len(self.doc["constants"]) + len(self.objs))
        self.assertEqual(self.doc["count"], n)


class Enums(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load("enums.json")

    def test_keys(self):
        for k in ("assembly_class", "assembly_type", "end_type", "operation_type", "ucs_type",
                  "ucs_object_type", "ucs_link_to_type", "variable_type", "parameter_type"):
            self.assertIn(k, self.doc)
            self.assertTrue(self.doc[k])
            for e in self.doc[k]:
                self.assertEqual(set(e), {"id", "name"})
                self.assertIsInstance(e["id"], int)

    def test_assembly_class(self):
        self.assertIn({"id": 1, "name": "Base Assembly"}, self.doc["assembly_class"])

    def test_operation_type(self):
        self.assertEqual(len(self.doc["operation_type"]), 20)


if __name__ == "__main__":
    unittest.main()
