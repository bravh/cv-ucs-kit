import json
import pathlib
import unittest

KIT = pathlib.Path(__file__).resolve().parent.parent
RAW = (KIT / "data" / "tree.json").read_text(encoding="utf-8")
T = json.loads(RAW)
N = T["nodes"]


class TestTree(unittest.TestCase):
    def test_jobs(self):
        self.assertGreaterEqual(T["jobs"], 20)

    def test_required_nodes(self):
        for c in ("Cab", "Case", "Face", "Interior", "DOR_OPEN", "DOR", "S_DSLAB"):
            self.assertIn(c, N)

    def test_door(self):
        self.assertEqual(N["DOR"]["kind"], "door")
        self.assertIn("S_DSLAB", N["DOR"]["children"])
        self.assertIn("DOR_OPEN", N["DOR"]["parents"])

    def test_cab_params(self):
        for p in ("DX", "DY", "DZ"):
            self.assertIn(p, N["Cab"]["params"])

    def test_kinds(self):
        kinds = {n["kind"] for n in N.values()}
        self.assertIn("operation", kinds)
        self.assertIn("hardware", kinds)

    def test_edges_are_nodes(self):
        for code, n in N.items():
            for k in list(n["children"]) + list(n["parents"]):
                self.assertIn(k, N, f"{code} edge {k}")

    def test_ascii(self):
        for code, n in N.items():
            self.assertTrue(code.isascii(), code)
            for p in n["params"]:
                self.assertTrue(p.isascii(), p)

    def test_no_values(self):
        self.assertNotIn('"value"', RAW)

    def test_levels(self):
        for c in ("Job", "Room", "Wall"):
            self.assertIn(c, N)
            self.assertEqual(N[c]["kind"], "structure")

    def test_no_shop_names(self):
        # The deny list is shop data and is not in the repository; the check runs
        # wherever the authoring corpus exists and is skipped everywhere else.
        deny_file = KIT / "authoring" / "corpus" / "shop_denylist.txt"
        if not deny_file.exists():
            self.skipTest("authoring corpus not present")
        deny = {ln.split("#")[0].strip().lower()
                for ln in deny_file.read_text(encoding="utf-8-sig").splitlines()}
        deny.discard("")
        exact = {d for d in deny if not d.endswith("*")}
        prefixes = tuple(d[:-1] for d in deny if d.endswith("*"))
        self.assertGreater(len(exact), 50)
        documented = {p.lower() for n in N.values()
                      for p, e in n["params"].items() if e["documented"]}
        names = ({p.lower() for n in N.values() for p in n["params"]} - documented)
        names |= {c.lower() for c, n in N.items() if not n["in_help"]}
        for name in sorted(names):
            self.assertNotIn(name, exact, name)
            self.assertFalse(prefixes and name.startswith(prefixes), name)

    def test_labels(self):
        for code, n in N.items():
            if "label" in n:
                self.assertIsInstance(n["label"], str, code)
                self.assertTrue(n["label"].strip(), code)
                self.assertLessEqual(len(n["label"]), 90, code)
                self.assertTrue(n["label"].isascii(), code)
        for code in ("DOR", "DWR", "DOR_OPEN", "Cab"):
            self.assertTrue(N[code].get("label"), code)

    def test_documented_flags(self):
        for code, n in N.items():
            self.assertIsInstance(n["in_help"], bool, code)
            for p, e in n["params"].items():
                self.assertIsInstance(e["documented"], bool, f"{code}.{p}")

    def test_core_params_kept(self):
        self.assertIn("DX", N["DOR"]["params"])
        self.assertIn("PID", N["DOR"]["params"])
        self.assertTrue(any(p.upper().startswith("_MS") for p in N["Room"]["params"]))

    def test_kinds_refined(self):
        self.assertEqual(N["WHITE"]["kind"], "color-layer")
        self.assertEqual(N["BBT"]["kind"], "board")
        allowed = {"structure", "container", "opening", "door", "board", "hardware",
                   "operation", "connection", "color-layer", "other"}
        for code, n in N.items():
            self.assertIn(n["kind"], allowed, code)


if __name__ == "__main__":
    unittest.main()
