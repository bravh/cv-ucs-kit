"""The shipped example scripts: index, headers, and a clean lint for every file."""
import json
import re
import sys
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "tools"))

from cvucs import lint_common, lint_js, lint_m  # noqa: E402
from cvucs.known import Known  # noqa: E402

EXAMPLES = KIT / "examples"
HEADER_LABELS = ("Title", "Language", "UCS type", "Applies to", "Pre-Build",
                 "What it does", "Parameters by menu", "Assumptions")
LANG_NAME = {"m": "UCS:M", "js": "UCS:JS"}
HEBREW = re.compile("[֐-׿יִ-ﭏ]")

INDEX = json.loads((EXAMPLES / "index.json").read_text(encoding="utf-8"))
KNOWN = Known.from_data()


def header_values(text, lang):
    """Return {label: value} read from the leading comment lines (';' for UCS:M, '//' for UCS:JS)."""
    prefix = ";" if lang == "m" else "//"
    labels = []
    values = {}
    for line in text.split("\n"):
        if not line.startswith(prefix):
            break
        body = line[len(prefix):].strip()
        m = re.match(r"^([A-Za-z][A-Za-z -]*):\s*(.*)$", body)
        if m and m.group(1) in HEADER_LABELS and m.group(1) not in values:
            labels.append(m.group(1))
            values[m.group(1)] = m.group(2).strip()
    return labels, values


class ExamplesIndex(unittest.TestCase):
    def test_index_lists_every_file_and_only_existing_files(self):
        listed = [it["file"] for it in INDEX["items"]]
        self.assertEqual(len(listed), len(set(listed)), "duplicate entries in index.json")
        on_disk = sorted(p.name for p in EXAMPLES.glob("*.ucs"))
        self.assertEqual(sorted(listed), on_disk)
        self.assertEqual(INDEX["count"], len(listed))

    def test_index_schema(self):
        self.assertEqual(INDEX["source"], "written for the kit")
        for it in INDEX["items"]:
            self.assertEqual(set(it), {"file", "language", "title", "applies_to", "ucs_type", "prebuild", "tags"},
                             it["file"])
            self.assertIn(it["language"], ("m", "js"), it["file"])
            self.assertIn(it["ucs_type"], ("Add", "Modify", "Delete"), it["file"])
            self.assertIsInstance(it["prebuild"], bool, it["file"])
            self.assertTrue(it["tags"], it["file"])
            for tag in it["tags"]:
                self.assertEqual(tag, tag.lower(), "%s: tag %r must be lower-case" % (it["file"], tag))
            self.assertTrue(it["file"].startswith(it["language"] + "-"), it["file"])

    def test_enough_examples(self):
        self.assertGreaterEqual(sum(1 for it in INDEX["items"] if it["language"] == "m"), 14)
        self.assertGreaterEqual(sum(1 for it in INDEX["items"] if it["language"] == "js"), 9)


class EveryExample(unittest.TestCase):
    def test_each_example(self):
        for it in INDEX["items"]:
            with self.subTest(file=it["file"]):
                path = EXAMPLES / it["file"]
                self.assertTrue(path.exists(), "missing file")
                text = lint_common.read_script(path)
                lang = it["language"]

                self.assertIsNone(HEBREW.search(text), "Hebrew text in the example")
                self.assertEqual(lint_common.detect_language(text), lang, "language is not detected as declared")

                labels, values = header_values(text, lang)
                self.assertEqual(labels, list(HEADER_LABELS), "header lines missing or out of order")
                first = text.split("\n", 1)[0]
                self.assertTrue(first.startswith(";Title:" if lang == "m" else "//Title:"),
                                "the first line must be the Title comment")
                self.assertEqual(values["Language"], LANG_NAME[lang])
                self.assertEqual(values["UCS type"], it["ucs_type"])
                self.assertIn(values["Pre-Build"], ("yes", "no"))
                self.assertEqual(values["Pre-Build"] == "yes", it["prebuild"])
                self.assertEqual(values["Title"], it["title"])
                for label in HEADER_LABELS:
                    self.assertTrue(values[label], "header line %s is empty" % label)

                findings = (lint_js.lint_js(text, KNOWN) if lang == "js" else lint_m.lint_m(text, KNOWN))
                bad = [f for f in findings if f.severity in ("error", "warning")]
                self.assertEqual(
                    bad, [],
                    "\n".join("line %d %s [%s] %s" % (f.line, f.severity, f.rule, f.message) for f in bad))

    def test_ucs_m_examples_follow_the_house_rules(self):
        for it in INDEX["items"]:
            if it["language"] != "m":
                continue
            with self.subTest(file=it["file"]):
                text = lint_common.read_script(EXAMPLES / it["file"])
                code = [ln for ln in text.split("\n") if ln.strip() and not ln.lstrip().startswith(";")]
                n_for_each = sum(1 for ln in code if re.match(r"^\s*for\s+each\b", ln, re.I))
                self.assertEqual(n_for_each, 1, "exactly one For Each per UCS:M script")
                # a created attribute must sit inside an existence guard
                if re.search(r"<(style|desc|lst)>\s*=", "\n".join(code)):
                    self.assertRegex("\n".join(code), r"(?i)==\s*null\s+then", "attribute created without a guard")

    def test_js_examples_use_the_lists_and_units_correctly(self):
        for it in INDEX["items"]:
            if it["language"] != "js":
                continue
            with self.subTest(file=it["file"]):
                text = lint_common.read_script(EXAMPLES / it["file"])
                code = "\n".join(ln for ln in text.split("\n") if not ln.lstrip().startswith("//"))
                self.assertNotRegex(code, r"\.length\b.*\bGetChildren|GetChildren\([^)]*\)\.length")
                if "AddCAD" in code:
                    self.assertIn("RemoveCAD", code)
                    self.assertLess(code.index("RemoveCAD"), code.index("AddCAD"))


if __name__ == "__main__":
    unittest.main()
