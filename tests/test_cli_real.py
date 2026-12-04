"""CLI behaviour against the kit's real data files (not the tiny fixtures)."""
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "tools"))

from cvucs import cli  # noqa: E402


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class RealDataCli(unittest.TestCase):
    def test_part_falls_back_to_tree_node(self):
        # DOR is a real tree object that the help's part-name list leaves out
        code, out, _ = run("part", "DOR")
        self.assertEqual(code, 0)
        self.assertIn("Kind: door", out)
        self.assertIn("DOR_OPEN", out)
        self.assertIn("S_DSLAB", out)

    def test_part_door_finds_the_container(self):
        code, out, _ = run("part", "door")
        self.assertEqual(code, 0)
        self.assertIn("DOR", [ln.split()[0] for ln in out.splitlines() if ln.strip()])
        self.assertIn("DRS", out)

    def test_part_drawer_front_finds_dwr(self):
        _, out, _ = run("part", "drawer", "front")
        self.assertIn("DWR", [ln.split()[0] for ln in out.splitlines() if ln.strip()])

    def test_part_opening_finds_door_opening(self):
        _, out, _ = run("part", "opening")
        self.assertIn("DOR_OPEN", [ln.split()[0] for ln in out.splitlines() if ln.strip()])

    def test_part_exact_node_prints_label(self):
        _, out, _ = run("part", "DOR")
        self.assertIn("Name: Door - the container", out)
        _, out, _ = run("tree", "DOR")
        self.assertIn("Label: Door - the container", out)

    def test_part_json_includes_tree_hits(self):
        _, out, _ = run("part", "door", "--json")
        codes = [m["code"] for m in json.loads(out)["matches"]]
        self.assertIn("DOR", codes)
        self.assertEqual(len(codes), len({c.upper() for c in codes}))

    def test_api_exact_prints_one_entry_and_a_related_line(self):
        _, out, _ = run("api", "ASM_CLASS_UPPER")
        lines = out.splitlines()
        self.assertEqual(len([l for l in lines if l.startswith("[JS] constant")]), 1)
        self.assertEqual(len([l for l in lines if l.startswith("Related:")]), 1)

    def test_part_from_help_list_still_wins(self):
        code, out, _ = run("part", "LU")
        self.assertEqual(code, 0)
        self.assertIn("Unfinished Left End", out)

    def test_path_is_the_usual_chain_and_hides_one_offs(self):
        code, out, _ = run("path", "Cab", "PULL", "--json")
        self.assertEqual(code, 0)
        paths = [p["ucs_path"] for p in json.loads(out)["paths"]]
        self.assertEqual(paths[0], "Cab.Face.DOR_OPEN.DOR.PULL")
        self.assertNotIn("Cab.DOR_OPEN.DOR.PULL", paths)

    def test_api_exact_match_prints_parameters(self):
        code, out, _ = run("api", "AddArcRad")
        self.assertEqual(code, 0)
        self.assertIn("double radius - Arc radius", out)
        self.assertIn("disagree", out)

    def test_enum_table_and_search(self):
        code, out, _ = run("enum")
        self.assertEqual(code, 0)
        self.assertIn("assembly_class", out)
        code, out, _ = run("enum", "assembly_class")
        self.assertEqual(code, 0)
        self.assertIn("1 = Base Assembly", out)
        code, out, _ = run("enum", "tall")
        self.assertEqual(code, 0)
        self.assertIn("Tall Assembly", out)
        code, _, _ = run("enum", "zzzzqq")
        self.assertEqual(code, 2)

    def test_tree_marks_names_the_help_does_not_document(self):
        code, out, _ = run("tree", "Room", "--all")
        self.assertEqual(code, 0)
        self.assertIn("[not in the help]", out)

    def test_lint_runs_for_each_language_alone(self):
        code, out, _ = run("lint", str(KIT / "tests" / "bad" / "m_endif.ucs"))
        self.assertEqual(code, 1)
        self.assertIn("m-endif", out)
        code, out, _ = run("lint", str(KIT / "tests" / "bad" / "js_wrong_case.ucs"))
        self.assertIn("js-wrong-case", out)


if __name__ == "__main__":
    unittest.main()
