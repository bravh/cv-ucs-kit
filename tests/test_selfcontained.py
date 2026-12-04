"""The released kit must work alone: no authoring folder, no network, no database,
no path outside its own folder."""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
SHIP = ["SKILL.md", "README.md", "LICENSE", "AGENTS.md", "data", "reference", "examples", "tools"]
FORBIDDEN = re.compile(
    r"\b(sqlcmd|pyodbc|pymssql|urllib|requests|http\.client|socket|ftplib|smtplib|subprocess)\b"
    r"|[A-Za-z]:\\\\?Users|OneDrive|localhost", re.I)


class SelfContained(unittest.TestCase):
    def test_tools_use_nothing_outside_the_kit(self):
        bad = []
        for f in (KIT / "tools").rglob("*.py"):
            for no, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                if FORBIDDEN.search(line):
                    bad.append("%s:%d %s" % (f.relative_to(KIT).as_posix(), no, line.strip()[:80]))
        self.assertEqual(bad, [], "\n".join(bad))

    def test_tools_import_only_the_standard_library(self):
        std = set(sys.stdlib_module_names) | {"cvucs", "__future__"}
        rx = re.compile(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w., ]+))", re.M)
        bad = []
        for f in (KIT / "tools").rglob("*.py"):
            for m in rx.finditer(f.read_text(encoding="utf-8")):
                mods = [m.group(1)] if m.group(1) else [x.strip().split(" ")[0] for x in m.group(2).split(",")]
                for mod in mods:
                    top = mod.lstrip(".").split(".")[0]
                    if mod.startswith(".") or not top:
                        continue
                    if top not in std:
                        bad.append("%s imports %s" % (f.name, mod))
        self.assertEqual(bad, [])

    def test_a_bare_copy_answers_lookups_from_another_folder(self):
        with tempfile.TemporaryDirectory(prefix="cv ucs kit ") as tmp:      # a path with spaces
            dst = Path(tmp) / "kit copy"
            dst.mkdir()
            for name in SHIP:
                src = KIT / name
                if not src.exists():
                    continue
                if src.is_dir():
                    shutil.copytree(src, dst / name, ignore=shutil.ignore_patterns("__pycache__"))
                else:
                    shutil.copy2(src, dst / name)
            self.assertFalse((dst / "authoring").exists())
            tool = str(dst / "tools" / "ucs.py")
            script = dst / "probe.ucs"
            script.write_text(";probe\nFor Each LU Part\n  If DX > 100mm Then\n    COMMENT = 'x'\n  End If\n",
                              encoding="utf-8")
            runs = [
                (["param", "_BD"], 0, "_BD"),
                (["part", "LU"], 0, "Unfinished Left End"),
                (["tree", "DOR"], 0, "DOR_OPEN"),
                (["path", "Cab", "PULL"], 0, "Cab.Face.DOR_OPEN.DOR.PULL"),
                (["api", "GetParameterValue"], 0, "GetParameterValue"),
                (["enum", "assembly_class"], 0, "Base Assembly"),
                (["lint", str(script)], 0, "0 error(s)"),
                (["param", "zzzzqqq"], 2, "No match"),
            ]
            for argv, code, needle in runs:
                p = subprocess.run([sys.executable, tool] + argv, cwd=tmp, capture_output=True, timeout=60)
                out = p.stdout.decode("utf-8", "replace")
                self.assertEqual(p.returncode, code, "%s -> %s %s" % (argv, p.returncode, p.stderr[:300]))
                self.assertIn(needle, out, argv)
            if (dst / "examples" / "index.json").exists():
                p = subprocess.run([sys.executable, tool, "examples"], cwd=tmp, capture_output=True, timeout=60)
                self.assertEqual(p.returncode, 0, p.stderr[:300])


if __name__ == "__main__":
    unittest.main()
