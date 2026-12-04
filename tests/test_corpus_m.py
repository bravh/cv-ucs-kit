"""Regression run of the UCS:M linter over the real corpus (authoring/corpus, local only)."""
import collections
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parent
sys.path.insert(0, str(KIT / "tools"))

from cvucs.known import Known  # noqa: E402
from cvucs.lint_common import read_script  # noqa: E402
from cvucs.lint_m import lint_m  # noqa: E402

CORPUS = KIT / "authoring" / "corpus"
DB_INDEX = CORPUS / "db" / "index.json"
PKG_INDEX = CORPUS / "pkg" / "index.json"


def _load_index(path):
    with open(str(path), "r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def _db_entries(disabled):
    for e in _load_index(DB_INDEX):
        if e.get("macro_type") == 0 and bool(e.get("disabled")) == disabled:
            yield "%s.ucs" % e["id"], e.get("name", ""), CORPUS / "db" / ("%s.ucs" % e["id"])


def _pkg_entries():
    if not PKG_INDEX.exists():
        return
    for e in _load_index(PKG_INDEX):
        if e.get("macro_type") == 0:
            yield e["file"], e.get("name", ""), CORPUS / "pkg" / e["file"]


def _run(entries, known):
    """Yield (file, name, finding, source_line) for every finding."""
    for fname, name, path in entries:
        if not path.exists():
            continue
        text = read_script(path)
        src = text.split("\n")
        for f in lint_m(text, known):
            line = src[f.line - 1].strip() if 0 < f.line <= len(src) else ""
            yield fname, name, f, line


@unittest.skipUnless(DB_INDEX.exists(), "authoring/corpus/db/index.json not present")
class CorpusMTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.known = Known.from_data()

    def test_enabled_db_scripts_have_no_errors(self):
        bad = []
        n = 0
        for fname, name, f, line in _run(_db_entries(False), self.known):
            if f.severity == "error":
                bad.append("%s [%s] line %d  %s: %s\n      > %s" % (fname, name, f.line, f.rule, f.message, line))
        for _ in _db_entries(False):
            n += 1
        self.assertGreater(n, 50)
        self.assertEqual(bad, [], "\n" + "\n".join(bad[:40]))

    def test_summary_for_disabled_db_and_pkg(self):
        """Not a pass/fail check: prints errors (3 examples per rule) and warning counts."""
        for label, entries in (("DB disabled", list(_db_entries(True))), ("PKG", list(_pkg_entries()))):
            errs = collections.defaultdict(list)
            warns = collections.Counter()
            hints = collections.Counter()
            for fname, name, f, line in _run(entries, self.known):
                if f.severity == "error":
                    errs[f.rule].append("%s:%d  %s" % (fname, f.line, line[:100]))
                elif f.severity == "warning":
                    warns[f.rule] += 1
                else:
                    hints[f.rule] += 1
            print("\n=== %s: %d scripts ===" % (label, len(entries)))
            print("errors by rule:")
            if not errs:
                print("  (none)")
            for rule in sorted(errs):
                print("  %-22s %d" % (rule, len(errs[rule])))
                for ex in errs[rule][:3]:
                    print("      " + ex)
            print("warnings by rule: " + (", ".join("%s=%d" % kv for kv in sorted(warns.items())) or "(none)"))
            print("hints by rule:    " + (", ".join("%s=%d" % kv for kv in sorted(hints.items())) or "(none)"))


if __name__ == "__main__":
    unittest.main()
