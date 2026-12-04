"""Regression run of the UCS:JS linter over the owner's real scripts (authoring/corpus, git-ignored).

Skipped when authoring/corpus/db/index.json is absent.
"""
import collections
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parent
sys.path.insert(0, str(KIT / "tools"))

from cvucs import lint_common, lint_js  # noqa: E402
from cvucs.known import Known  # noqa: E402

DB = KIT / "authoring" / "corpus" / "db"
INDEX = DB / "index.json"


def _entries():
    with open(str(INDEX), "r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def _script(entry):
    return lint_common.read_script(DB / ("%s.ucs" % entry["id"]))


@unittest.skipUnless(INDEX.exists(), "authoring/corpus/db/index.json not present")
class CorpusJsTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.known = Known.from_data()
        cls.entries = _entries()
        cls.js = [e for e in cls.entries if e.get("macro_type") == 1]

    def _lint(self, entry):
        text = _script(entry)
        return text, lint_js.lint_js(text, self.known)

    def test_no_errors_in_js_scripts(self):
        """Zero errors on the JS scripts. Enabled ones are the contract; disabled ones are real
        scripts too, so they are held to the same bar (the owner's DB has none enabled)."""
        self.assertTrue(self.js, "no macro_type == 1 scripts in the corpus index")
        bad = []
        for e in self.js:
            text, found = self._lint(e)
            lines = text.split("\n")
            for f in found:
                if f.severity == "error":
                    src = lines[f.line - 1].strip() if 0 < f.line <= len(lines) else ""
                    bad.append("%s.ucs  %r (disabled=%s)  line %d  [%s]  %s\n      %s"
                               % (e["id"], e["name"], e.get("disabled"), f.line, f.rule, f.message, src))
        self.assertEqual(bad, [], "errors on real JS scripts:\n" + "\n".join(bad))

    def test_detect_language_on_db_corpus(self):
        wrong = []
        for e in self.entries:
            text = _script(e)
            got = lint_common.detect_language(text)
            if e.get("macro_type") == 1 and got != "js":
                wrong.append("%s.ucs %r macro_type=1 -> %s" % (e["id"], e["name"], got))
            elif e.get("macro_type") == 0 and len(text.strip()) > 40 and got != "m":
                wrong.append("%s.ucs %r macro_type=0 (%d chars) -> %s"
                             % (e["id"], e["name"], len(text), got))
        self.assertEqual(wrong, [], "detect_language misclassified:\n" + "\n".join(wrong))

    def test_report_warnings_and_hints(self):
        """Informational: prints warnings and hints by rule, up to 3 example lines each. Never fails."""
        by_rule = collections.defaultdict(list)
        for e in self.js:
            text, found = self._lint(e)
            lines = text.split("\n")
            for f in found:
                if f.severity == "error":
                    continue
                src = lines[f.line - 1].strip()[:110] if 0 < f.line <= len(lines) else ""
                by_rule[(f.severity, f.rule)].append((e["id"], f.line, src))
        print("\n--- UCS:JS corpus: warnings and hints (%d scripts) ---" % len(self.js))
        if not by_rule:
            print("(none)")
        for (sev, rule), items in sorted(by_rule.items()):
            print("%-8s %-26s %d" % (sev, rule, len(items)))
            for sid, ln, src in items[:3]:
                print("           %s.ucs:%d  %s" % (sid, ln, src))


if __name__ == "__main__":
    unittest.main()
