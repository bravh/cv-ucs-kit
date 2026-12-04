"""Tests for the cvucs lookup CLI. Uses tiny fixtures under tests/fixtures."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parent
FIX_DATA = HERE / "fixtures" / "data"
FIX_EX = HERE / "fixtures" / "examples"
sys.path.insert(0, str(KIT / "tools"))

from cvucs import cli  # noqa: E402
from cvucs.known import Known  # noqa: E402


def run(*argv, env=None):
    """Run cli.main in-process; return (code, stdout, stderr)."""
    old = dict(os.environ)
    os.environ["CVUCS_DATA_DIR"] = str(FIX_DATA)
    os.environ["CVUCS_EXAMPLES_DIR"] = str(FIX_EX)
    if env:
        os.environ.update(env)
    out, err = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(list(argv))
    finally:
        os.environ.clear()
        os.environ.update(old)
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    def test_param_exact(self):
        code, out, _ = run("param", "_BD")
        self.assertEqual(code, 0)
        self.assertIn("_BD", out.splitlines()[0])
        self.assertIn("depth of a base cabinet", out)
        self.assertIn("Type: Measurement", out)
        self.assertIn("Applies to: Room", out)
        self.assertNotIn("Values:", out)  # empty fields omitted

    def test_param_words_search(self):
        code, out, _ = run("param", "base cabinet depth")
        self.assertEqual(code, 0)
        self.assertIn("_BD", out)

    def test_part_by_display_name(self):
        code, out, _ = run("part", "left end")
        self.assertEqual(code, 0)
        self.assertIn("LU", out)
        self.assertIn("Unfinished Left End", out)

    def test_tree_shows_children(self):
        code, out, _ = run("tree", "DOR")
        self.assertEqual(code, 0)
        self.assertIn("Children:", out)
        self.assertIn("PULL", out)
        self.assertIn("S_DSLAB", out)
        self.assertIn("Parents:", out)
        self.assertIn("system 28, ucs 2", out)

    def test_path_cab_to_pull(self):
        code, out, _ = run("path", "Cab", "PULL")
        self.assertEqual(code, 0)
        self.assertIn("Cab.Face.DOR_OPEN.DOR.PULL", out)

    def test_api_symbol(self):
        code, out, _ = run("api", "GetParameterValue")
        self.assertEqual(code, 0)
        self.assertIn("JS", out)
        self.assertIn("Assembly", out)
        code, out, _ = run("api", "round")
        self.assertEqual(code, 0)
        self.assertIn("UCS:M", out)

    def test_json_flag_is_valid_json(self):
        for args in (("param", "_BD"), ("part", "LU"), ("tree", "DOR"),
                     ("path", "Cab", "PULL"), ("api", "SetParameter"),
                     ("examples", "list")):
            code, out, _ = run(*args, "--json")
            self.assertEqual(code, 0, args)
            json.loads(out)

    def test_lookup_not_found_exit_2(self):
        code, out, err = run("param", "zzzz")
        self.assertEqual(code, 2)
        self.assertIn('No match for "zzzz".', out + err)
        self.assertNotIn("Traceback", out + err)

    def test_empty_query_usage_exit_2(self):
        code, out, err = run("param")
        self.assertEqual(code, 2)
        self.assertIn("usage", (out + err).lower())
        code, out, err = run("param", "  ")
        self.assertEqual(code, 2)
        self.assertNotIn("Traceback", out + err)

    def test_missing_data_file_exit_2(self):
        with tempfile.TemporaryDirectory() as d:
            code, out, err = run("param", "_BD", env={"CVUCS_DATA_DIR": d})
        self.assertEqual(code, 2)
        self.assertIn("system_parameters.json", err)
        self.assertEqual(len(err.strip().splitlines()), 1)
        self.assertNotIn("Traceback", err)

    def test_cli_runs_from_other_cwd(self):
        env = dict(os.environ, CVUCS_DATA_DIR=str(FIX_DATA),
                   CVUCS_EXAMPLES_DIR=str(FIX_EX))
        p = subprocess.run(
            [sys.executable, str(KIT / "tools" / "ucs.py"), "part", "LU"],
            cwd=tempfile.gettempdir(), env=env, capture_output=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("Unfinished Left End", p.stdout.decode("utf-8"))

    def test_stdout_utf8_hebrew(self):
        env = dict(os.environ, CVUCS_DATA_DIR=str(FIX_DATA),
                   CVUCS_EXAMPLES_DIR=str(FIX_EX))
        env.pop("PYTHONIOENCODING", None)
        env["PYTHONUTF8"] = "0"
        p = subprocess.run(
            [sys.executable, str(KIT / "tools" / "ucs.py"), "examples", "hebrew"],
            cwd=tempfile.gettempdir(), env=env, capture_output=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("ידית", p.stdout.decode("utf-8"))

    def test_known_from_data(self):
        old = os.environ.get("CVUCS_DATA_DIR")
        os.environ["CVUCS_DATA_DIR"] = str(FIX_DATA)
        try:
            k = Known.from_data()
        finally:
            if old is None:
                del os.environ["CVUCS_DATA_DIR"]
            else:
                os.environ["CVUCS_DATA_DIR"] = old
        self.assertIn("LU", k.parts)
        self.assertIn("DOR_OPEN", k.tree_nodes)
        self.assertIn("_BD", k.params)
        self.assertIn("_BDPRF", k.params)
        self.assertIn("_MATTHICK", k.params)
        self.assertIn("_DORTHICK", k.params)  # from tree.json
        self.assertIn("meas", k.value_types)
        self.assertIn("assembly", k.for_each_classes)
        self.assertIn("route", k.dim_classes)
        self.assertIn("round", k.functions)
        self.assertIn("then", k.keywords)
        self.assertIn("GetParameterValue", k.js_members)
        self.assertIn("Name", k.js_members)
        self.assertIn("Imperial", k.js_globals)
        self.assertIn("VAL_MEASUREMENT", k.js_constants)

    def test_known_tolerates_missing_files(self):
        with tempfile.TemporaryDirectory() as d:
            old = os.environ.get("CVUCS_DATA_DIR")
            os.environ["CVUCS_DATA_DIR"] = d
            try:
                k = Known.from_data()
            finally:
                if old is None:
                    del os.environ["CVUCS_DATA_DIR"]
                else:
                    os.environ["CVUCS_DATA_DIR"] = old
        self.assertEqual(k.parts, set())

    def test_help(self):
        for args in (["--help"], ["param", "--help"], ["tree", "--help"]):
            code, out, _ = run(*args)
            self.assertEqual(code, 0)
            self.assertIn("ucs.py", out)
            self.assertIn("Example", out)


if __name__ == "__main__":
    unittest.main()
