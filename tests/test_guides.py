"""The reference guides must agree with the kit's own data and linters.

- every guide exists and ends with its "Not known" list;
- every complete script shown in a guide lints with zero errors (blocks shown as
  mistakes are skipped: a line with "wrong" just above the block, or inside it);
- every upper-case code name written in backticks resolves in data/ (or is on the
  reviewed list in tests/guide_names_allow.txt, or is a U_ example name).
"""
import re
import sys
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
REF = KIT / "reference"
sys.path.insert(0, str(KIT / "tools"))

from cvucs import lint_js, lint_m, store  # noqa: E402
from cvucs.known import Known  # noqa: E402

GUIDES = ["01-mental-model.md", "02-object-tree.md", "03-parts-catalog.md",
          "04-ucs-m-language.md", "05-ucs-js-api.md", "06-shapes-cad-ops.md",
          "07-equations.md", "08-menus.md", "09-patterns.md", "10-pitfalls.md",
          "11-live-system.md"]

RE_FENCE = re.compile(r"^(`{3,})\s*([A-Za-z-]*)\s*$")
RE_FOR_EACH = re.compile(r"^\s*for\s+each\s+\S.*\s\w+\s*(;.*)?$", re.I | re.M)
RE_WRONG = re.compile(r"\b(wrong|mistake|do not write|don't write|bad|fails|invalid|broken|not valid)\b", re.I)
RE_PLACEHOLDER = re.compile(r"<[a-z][^<>\n]*>|\.\.\.|…")
RE_NAME = re.compile(r"`([A-Z_][A-Z0-9_]{2,})`")


def blocks(text):
    """Yield (first_line_no, info, body, context_above) for every fenced block."""
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        m = RE_FENCE.match(lines[i])
        if not m:
            i += 1
            continue
        fence, info, start = m.group(1), m.group(2).lower(), i + 1
        j = start
        while j < len(lines) and not lines[j].startswith(fence):
            j += 1
        above = [ln for ln in lines[max(0, i - 6):i] if ln.strip()][-3:]
        yield start + 1, info, "\n".join(lines[start:j]), "\n".join(above)
        i = j + 1


def guide_scripts():
    for name in GUIDES:
        path = REF / name
        if not path.exists():
            continue
        for line, info, body, above in blocks(path.read_text(encoding="utf-8")):
            if info.endswith("-bad"):
                continue                      # labelled as a mistake (10-pitfalls.md)
            if RE_WRONG.search(above) or RE_WRONG.search(body.splitlines()[0] if body else ""):
                continue
            if RE_PLACEHOLDER.search(body):
                continue                      # a template or a syntax form, not a script
            if info in ("js", "javascript", "ucsjs"):
                yield name, line, "js", body
            elif info in ("", "ucs", "text", "ucsm") and RE_FOR_EACH.search(body):
                yield name, line, "m", body


def known_names():
    names = set()
    for fn in ("system_parameters", "material_parameters"):
        for it in store.load(fn)["items"]:
            names.add(it["name"].upper())
            names.update(a.upper() for a in it.get("aliases", []))
    names.update(it["code"].upper() for it in store.load("part_names")["items"])
    tree = store.load("tree")["nodes"]
    for code, node in tree.items():
        names.add(code.upper())
        names.update(v.upper() for v in node.get("variants", []) or [])
        names.update(p.upper() for p in node.get("params", {}))
    m = store.load("ucs_m")
    names.update(o["name"].upper() for o in m.get("operation_names", []))
    for key in ("for_each_classes", "dim_classes", "keywords"):
        names.update(x.upper() for x in m.get(key, []))
    names.update(f["name"].upper() for f in m.get("functions", []))
    js = store.load("js_api")
    names.update(c["name"].upper() for c in js.get("constants", []))
    names.update(g["name"].upper() for g in js.get("globals", []))
    for obj in js.get("objects", {}).values():
        names.update(x["name"].upper() for x in obj.get("properties", []) + obj.get("methods", []))
    allow = KIT / "tests" / "guide_names_allow.txt"
    if allow.exists():
        for ln in allow.read_text(encoding="utf-8").splitlines():
            ln = ln.split("#")[0].strip()
            if ln:
                names.add(ln.upper())
    return names


class Guides(unittest.TestCase):
    def test_all_guides_exist_and_close_with_not_known(self):
        for name in GUIDES:
            path = REF / name
            self.assertTrue(path.exists(), name)
            text = path.read_text(encoding="utf-8")
            self.assertTrue(re.search(r"(?im)^#+ .*not known", text), name + ": no 'Not known' heading")
            self.assertTrue("tools/ucs.py" in text, name + ": no lookup command")
            self.assertFalse("KIT\\" in text, name + ": placeholder path left in")

    def test_complete_scripts_lint_without_errors(self):
        known = Known.from_data()
        checked, failures = 0, []
        for name, line, lang, body in guide_scripts():
            checked += 1
            found = (lint_js.lint_js if lang == "js" else lint_m.lint_m)(body, known)
            errs = [f for f in found if f.severity == "error"]
            if errs:
                failures.append("%s:%d [%s] %s" % (name, line, lang, "; ".join(
                    "%s line %d: %s" % (f.rule, f.line, f.message) for f in errs[:3])))
        self.assertGreaterEqual(checked, 20, "too few scripts found: the block detection is off")
        self.assertEqual(failures, [], "\n" + "\n".join(failures))

    def test_scripts_use_only_known_names(self):
        # the linters report unknown classes, parts, members and constants as warnings
        known = Known.from_data()
        unknown = []
        for name, line, lang, body in guide_scripts():
            found = (lint_js.lint_js if lang == "js" else lint_m.lint_m)(body, known)
            for f in found:
                if f.severity == "warning" and "unknown" in f.rule:
                    unknown.append("%s:%d [%s] %s line %d: %s"
                                   % (name, line, lang, f.rule, f.line, f.message))
        self.assertEqual(unknown, [], "\n" + "\n".join(unknown))

    def test_entry_files_point_at_things_that_exist(self):
        # SKILL.md and the other entry points name guides, guide sections, patterns and examples
        heads = {}
        for name in GUIDES:
            text = (REF / name).read_text(encoding="utf-8")
            heads[name] = set(re.findall(r"(?m)^#{2,4} (\d+(?:\.\d+)?[a-z]?)[. ]", text))
        for entry in ("SKILL.md", "AGENTS.md", "GEMINI.md", "README.md"):
            text = (KIT / entry).read_text(encoding="utf-8")
            for ref in set(re.findall(r"reference/([\w.-]+\.md)", text)):
                self.assertTrue((REF / ref).exists(), "%s names reference/%s" % (entry, ref))
            for ex in set(re.findall(r"examples/([\w.-]+\.ucs)", text)):
                self.assertTrue((KIT / "examples" / ex).exists(), "%s names examples/%s" % (entry, ex))
        skill = (KIT / "SKILL.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(skill.splitlines()), 200, "SKILL.md must stay short")
        for sec in re.findall(r"08-menus\.md`\s+section (\d+(?:\.\d+)?)", skill):
            self.assertIn(sec, heads["08-menus.md"], "SKILL.md names 08-menus.md section " + sec)
        for sec in re.findall(r"03-parts-catalog\.md`\s+section (\d+(?:\.\d+)?)", skill):
            self.assertIn(sec, heads["03-parts-catalog.md"], "SKILL.md names 03 section " + sec)
        for nums in re.findall(r"[Pp]atterns? ((?:\d+(?:, )?)+)", skill):
            for n in re.findall(r"\d+", nums):
                self.assertIn(n, heads["09-patterns.md"], "SKILL.md names pattern " + n)
        self.assertIn("Before you answer", (REF / "10-pitfalls.md").read_text(encoding="utf-8"))

    def test_lookup_answers_everyday_words(self):
        # words trial agents typed that once returned nothing
        from cvucs import lookup
        toe = [it["code"] for _t, it in lookup.part_search("toe kick", 10)]
        self.assertIn("FT", toe)
        names = [(e["category"], e["name"]) for _t, e in lookup.api_search("Pull", 10)]
        self.assertIn(("Dim class", "Pull"), names)
        self.assertIn(("For Each class", "Pull"), names)

    def test_named_parts_resolve(self):
        # codes a guide presents as a part / node / operation name: `CODE` followed by
        # one of the words below within the same table row or sentence
        known = known_names()
        rx = re.compile(r"`([A-Z_][A-Z0-9_]{1,})`\s+(?:Part|Operation|Opening|Assembly|Door|Hinge|Pull)\b")
        missing = {}
        for name in GUIDES:
            path = REF / name
            if not path.exists():
                continue
            for tok in rx.findall(path.read_text(encoding="utf-8")):
                if not tok.startswith("U_") and tok not in known:
                    missing.setdefault(tok, set()).add(name[:2])
        listing = ", ".join("%s(%s)" % (k, "/".join(sorted(v))) for k, v in sorted(missing.items()))
        self.assertEqual(len(missing), 0, "codes in guides that are not in data/: " + listing)


if __name__ == "__main__":
    unittest.main()
