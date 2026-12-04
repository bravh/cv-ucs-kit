"""Tests for the UCS:M linter (tools/cvucs/lint_m.py)."""
import codecs
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parent
sys.path.insert(0, str(KIT / "tools"))

from cvucs.known import Known  # noqa: E402
from cvucs.lint_common import read_script  # noqa: E402
from cvucs.lint_m import lint_m  # noqa: E402


class StubKnown(object):
    """Minimal stand-in for Known with a tiny vocabulary."""
    def __init__(self, **over):
        self.parts = {"DOR", "DWR", "PT", "S_DSLAB"}
        self.tree_nodes = {"CAB", "INTERIOR"}
        self.params = {"_PRODVER", "_CABTYPE"}
        self.value_types = {"meas", "int", "bool", "text", "deg", "dec", "style", "desc", "val", "crncy", "lst"}
        self.for_each_classes = {"part", "assembly", "opening", "door", "operation", "hinge", "linebore", "pull"}
        self.dim_classes = {"route", "part", "hardware", "hinge", "hole", "linebore", "line", "pull", "dado"}
        self.functions = {"imp", "round", "sin", "cos"}
        self.keywords = {"if", "then", "end", "else", "while", "do", "for", "each", "dim", "as", "new"}
        for k, v in over.items():
            setattr(self, k, v)


K = StubKnown()


def lint(text, known=K):
    return lint_m(text, known)


def rules(findings, severity=None):
    return [f.rule for f in findings if severity is None or f.severity == severity]


def errors(findings):
    return [f for f in findings if f.severity == "error"]


class LintMTests(unittest.TestCase):

    def test_endif_is_error(self):
        f = lint("For Each CAB Assembly\n If X == 1 Then\n  Y<int> = 2\n EndIf\n")
        self.assertIn("m-endif", rules(f, "error"))
        f = lint("For Each CAB Assembly\n If X == 1 Then\n  Y<int> = 2\n ElseIf X == 2 Then\n  Y<int> = 3\n End If\n")
        self.assertIn("m-endif", rules(f, "error"))

    def test_hash_comment_is_error(self):
        f = lint("For Each CAB Assembly\n # note\n X<int> = 1\n")
        self.assertEqual([x.line for x in f if x.rule == "m-foreign-comment"], [2])

    def test_slash_comment_is_error(self):
        f = lint("For Each CAB Assembly\n // note\n X<int> = 1\n")
        self.assertIn("m-foreign-comment", rules(f, "error"))
        f = lint("For Each CAB Assembly\n /* a\n b */\n X<int> = 1\n")
        self.assertIn("m-foreign-comment", rules(f, "error"))
        self.assertEqual(len([x for x in f if x.rule == "m-foreign-comment"]), 1)
        f = lint("For Each CAB Assembly\n REM note\n X<int> = 1\n")
        self.assertIn("m-foreign-comment", rules(f, "error"))

    def test_unknown_value_tag_is_error(self):
        f = lint("For Each CAB Assembly\n X<money> = 5\n")
        hit = [x for x in f if x.rule == "m-unknown-tag"]
        self.assertEqual(len(hit), 1)
        self.assertEqual(hit[0].severity, "error")
        self.assertIn("money", hit[0].message)
        # comparisons are not tags
        f = lint("For Each CAB Assembly\n If A<B Then\n  X<int> = 1\n End If\n If A < B and C > D Then\n  X<int> = 1\n End If\n")
        self.assertNotIn("m-unknown-tag", rules(f))

    def test_unbalanced_if_is_error(self):
        f = lint("For Each CAB Assembly\n If X == 1 Then\n  Y<int> = 2\n")
        self.assertIn("m-unbalanced", rules(f, "error"))
        self.assertTrue(any("missing 1" in x.message for x in f if x.rule == "m-unbalanced"))
        f = lint("For Each CAB Assembly\n Y<int> = 2\n End If\n")
        self.assertEqual([x.line for x in f if x.rule == "m-unbalanced"], [3])
        f = lint("For Each CAB Assembly\n Else\n Y<int> = 2\n")
        self.assertEqual([x.line for x in f if x.rule == "m-unbalanced"], [2])

    def test_missing_end_while_is_error(self):
        f = lint("For Each CAB Assembly\n _N = 1\n While _N < 5 Do\n  _N += 1\n")
        self.assertIn("m-unbalanced", rules(f, "error"))
        f = lint("For Each CAB Assembly\n While _N < 5 Do\n  If _N == 1 Then\n  End While\n End If\n")
        self.assertIn("m-unbalanced", rules(f, "error"))

    def test_basic_script_is_error(self):
        src = ("' Calculate the price\n"
               "IF X > 5 THEN\n"
               "  Price = IIF(X > 9, 1, 2)\n"
               "  Mat$ = \"x\"\n"
               "ENDIF\n")
        f = lint(src)
        got = set(rules(f, "error"))
        self.assertTrue({"m-foreign-comment", "m-endif", "m-foreign-syntax"} <= got, got)
        self.assertGreaterEqual(len(errors(f)), 4)
        f = lint("Dim x As Integer\nSub Main()\nEnd Sub\n")
        self.assertEqual(rules(f, "error").count("m-foreign-syntax"), 3)

    def test_python_script_is_error(self):
        f = lint("def setup(x):\n    if x > 5:\n        return 1\n    elif x:\n        return 2\n")
        self.assertIn("m-foreign-syntax", rules(f, "error"))
        self.assertGreaterEqual(len([x for x in f if x.rule == "m-foreign-syntax"]), 3)
        f = lint("var a = 5\nfunction (x) {\n}\n")
        self.assertGreaterEqual(len([x for x in f if x.rule == "m-foreign-syntax"]), 3)

    def test_unknown_part_is_warning_with_suggestion(self):
        f = lint("For Each DOOR Part\n X<int> = 1\n")
        hit = [x for x in f if x.rule == "m-unknown-part"]
        self.assertEqual(len(hit), 1)
        self.assertEqual(hit[0].severity, "warning")
        self.assertIn("DOR", hit[0].suggestions)
        # list with @n, '*' and Cab are fine
        f = lint("For Each DOR | DWR@2 | * | Cab Part\n X<int> = 1\n")
        self.assertNotIn("m-unknown-part", rules(f))

    def test_unknown_dim_class_warning(self):
        f = lint("For Each CAB Assembly\n Dim B As New Rout\n B.X<meas> = 1mm\n")
        hit = [x for x in f if x.rule == "m-unknown-class"]
        self.assertEqual(len(hit), 1)
        self.assertEqual(hit[0].severity, "warning")
        self.assertIn("route", hit[0].suggestions)
        f = lint("For Each CAB Assemblyy\n X<int> = 1\n")
        self.assertIn("m-unknown-class", rules(f, "warning"))

    def test_case_insensitive_keywords(self):
        src = ("for each dor part\n"
               "IF X == 1 THEN\n"
               "  Y<INT> = 2\n"
               "ELSE\n"
               "  Y<Int> = 3\n"
               "END IF\n"
               "WHILE Y < 5 DO\n"
               "  Y += 1\n"
               "End While\n")
        f = lint(src)
        self.assertEqual(rules(f, "error"), [])
        self.assertEqual(rules(f, "warning"), [])

    def test_quotes_are_strings_not_comments(self):
        src = ("For Each CAB Assembly\n"
               "  X<text> = 'abc'\n"
               "  Y<text> = 'a ; not a comment' ; real comment\n"
               "  Z<lst> = '<lst> A=1|B=2'\n"
               "  If X == 'it' Then\n"
               "  End If\n")
        f = lint(src)
        self.assertEqual(errors(f), [], [x.as_dict() for x in f])

    def test_brace_substitution_and_lst_in_string(self):
        src = ("For Each CAB Assembly\n"
               "  _MoreCon{_Side}<bool> = False\n"
               "  NAME<text> = '00{_Side} text'\n"
               "  Cab.Interior.BO@{_Count<int>}.Y = 1\n"
               "  Price<dec> := {U_Price<dec>}\n"
               "  Pick<desc> = '<lst> A=1|B=2'\n"
               "  Pick<style> = 1\n")
        f = lint(src)
        self.assertEqual(errors(f), [], [x.as_dict() for x in f])
        self.assertNotIn("m-unknown-tag", rules(f))
        self.assertNotIn("m-unknown-param", rules(f))

    def test_multiline_lst_string(self):
        src = ("For Each CAB Assembly\n"
               "  Pick<text> = '<lst>Val 2=2\n"
               "|Val 1=1|Val 3=3'\n"
               "  If Pick == 1 Then\n"
               "  End If\n")
        f = lint(src)
        self.assertEqual(errors(f), [], [x.as_dict() for x in f])
        f = lint("For Each CAB Assembly\n  Pick<text> = '<lst>Val 2=2\n|Val 1=1\n")
        self.assertIn("m-string", rules(f, "error"))

    def test_unterminated_string_is_error(self):
        f = lint("For Each CAB Assembly\n  NAME<text> = 'abc\n  X<int> = 1\n")
        self.assertEqual([(x.line, x.rule) for x in f if x.rule == "m-string"], [(2, "m-string")])

    def test_lint_reads_utf16_and_bom(self):
        text = ("; הערה בעברית\n"
                "For Each CAB Assembly\n"
                "  NAME<text> = 'שלום עולם'\n"
                "  If Cab.DX > 5 Then\n"
                "    X<int> = 1\n"
                "  EndIf\n")
        encodings = {
            "utf8bom": codecs.BOM_UTF8 + text.encode("utf-8"),
            "utf16le": codecs.BOM_UTF16_LE + text.encode("utf-16-le"),
            "utf16le_crlf": codecs.BOM_UTF16_LE + text.replace("\n", "\r\n").encode("utf-16-le"),
            "cp1255": text.encode("cp1255"),
            "utf8": text.encode("utf-8"),
        }
        results = {}
        with tempfile.TemporaryDirectory() as td:
            for name, raw in encodings.items():
                p = os.path.join(td, name + ".ucs")
                with open(p, "wb") as fh:
                    fh.write(raw)
                src = read_script(p)
                results[name] = [x.as_dict() for x in lint(src)]
        base = results["utf8"]
        self.assertTrue(any(x["rule"] == "m-endif" for x in base))
        for name, res in results.items():
            self.assertEqual(res, base, name)

    def test_semicolon_comment_after_code(self):
        src = ("For Each CAB Assembly ; header\n"
               "  X<int> = 1 ; EndIf # // 'unterminated <money>\n"
               "  ; # full line\n")
        f = lint(src)
        self.assertEqual(f, [], [x.as_dict() for x in f])

    def test_hebrew_identifiers_and_strings_clean(self):
        src = ("For Each DOR Part\n"
               "  מידה<meas> = 10mm ; הערה\n"
               "  NAME = 'דלת {_Name} עליונה'\n"
               "  If מידה > 5mm Then\n"
               "    COMMENT = 'שלום'\n"
               "  End If\n")
        f = lint(src)
        self.assertEqual(errors(f), [], [x.as_dict() for x in f])

    def test_divider_script_clean(self):
        for s in ("", "\n", ";\n", ";צירים - פתיחות וכו\n", "; ----\n", "Dim A As New Part"):
            f = lint(s)
            self.assertEqual(errors(f), [], s)
            self.assertNotIn("m-no-foreach", rules(f), s)

    def test_public_declaration_clean(self):
        src = ("Public U_NUM<int> = 65\n"
               "For Each CAB Assembly\n"
               "  If U_NUM == 65 Then\n"
               "    Exit\n"
               "  End If\n"
               "  exit\n")
        f = lint(src)
        self.assertEqual(f, [], [x.as_dict() for x in f])

    def test_empty_known_sets_skip_name_checks(self):
        empty = StubKnown(parts=set(), tree_nodes=set(), params=set(), value_types=set(),
                          for_each_classes=set(), dim_classes=set(), functions=set(), keywords=set())
        src = ("For Each ZZZZ Wrongclass\n"
               "  Dim B As New Nonsense\n"
               "  X<int> = _NOTAPARAM\n"
               "  Y<meas> = 0\n")
        f = lint(src, empty)
        self.assertEqual([x.rule for x in f if x.rule in ("m-unknown-part", "m-unknown-class", "m-unknown-param")], [])
        self.assertEqual(errors(f), [])
        # the built-in tag list still applies when value_types is empty
        f = lint("For Each CAB Assembly\n X<money> = 1\n", empty)
        self.assertIn("m-unknown-tag", rules(f, "error"))
        f = lint("For Each CAB Assembly\n X<lst> = 1\n Y<crncy> = 1\n", empty)
        self.assertNotIn("m-unknown-tag", rules(f))

    def test_findings_have_positions(self):
        src = ("For Each DOOR Part\n"
               "  X<money> = 1\n"
               "  EndIf\n")
        f = lint(src)
        self.assertTrue(f)
        for x in f:
            self.assertGreaterEqual(x.line, 1)
            self.assertGreaterEqual(x.col, 1)
            self.assertTrue(x.message)
            self.assertIn(x.severity, ("error", "warning", "hint"))
            self.assertIsInstance(x.suggestions, list)
        tag = [x for x in f if x.rule == "m-unknown-tag"][0]
        self.assertEqual((tag.line, tag.col), (2, 4))
        part = [x for x in f if x.rule == "m-unknown-part"][0]
        self.assertEqual((part.line, part.col), (1, 10))
        self.assertEqual(f, sorted(f, key=lambda x: (x.line, x.col, x.rule)))

    def test_hints(self):
        f = lint("For Each CAB Assembly\n U<bool> = 0\n U<style> = 1\n U<desc> = 'x'\n")
        self.assertEqual([x.severity for x in f if x.rule == "m-attr-no-guard"], ["hint"])
        f = lint("For Each CAB Assembly\n If U == null Then\n U<bool> = 0\n U<style> = 1\n End If\n")
        self.assertNotIn("m-attr-no-guard", rules(f))
        f = lint("For Each CAB Assembly\n G<meas> = 12.5\n H<meas> = 12.5mm\n I<meas> = Imp(1)\n J<meas> = 0\n")
        self.assertEqual([x.line for x in f if x.rule == "m-meas-no-unit"], [2])

    def test_no_foreach_warning(self):
        f = lint("A<int> = 1\nB<int> = 2\nC<int> = 3\nD<int> = 4\n")
        self.assertEqual(rules(f, "warning"), ["m-no-foreach"])

    def test_real_known_data(self):
        known = Known.from_data()
        f = lint_m("For Each DOOR Part\n X<int> = 1\n", known)
        part = [x for x in f if x.rule == "m-unknown-part"]
        self.assertEqual(len(part), 1)
        self.assertIn("DOR", part[0].suggestions)
        f = lint_m("For Each DOR | DWR Part\n If Cab.DX > 5mm Then\n  X<meas> = 5mm\n End If\n", known)
        self.assertEqual(errors(f), [])
        self.assertEqual(rules(f, "warning"), [])

    def test_seeded_bad_scripts(self):
        known = Known.from_data()
        bad = sorted((HERE / "bad").glob("m_*.ucs"))
        self.assertGreaterEqual(len(bad), 20)
        for p in bad:
            text = read_script(p)
            m = re.match(r";\s*expect:\s*(\S+)", text)
            self.assertIsNotNone(m, "%s has no '; expect:' first line" % p.name)
            expected = m.group(1)
            got = lint_m(text, known)
            self.assertIn(expected, [x.rule for x in got],
                          "%s: expected %s, got %s" % (p.name, expected, [(x.rule, x.line) for x in got]))


class CrossLanguageNames(unittest.TestCase):
    def test_imperial_is_the_javascript_name(self):
        got = lint("For Each DOR Part\nDY -= Imperial(3)\n")
        self.assertIn("m-foreign-syntax", rules(got, "error"))

    def test_imp_and_unit_suffix_are_accepted(self):
        for line in ("DY -= Imp(3)", "DY -= 3mm"):
            got = lint("For Each DOR Part\n%s\n" % line)
            self.assertNotIn("m-foreign-syntax", rules(got), line)

    def test_cabinet_class_suggests_assembly(self):
        got = lint("For Each DOR Cabinet\nDY -= 1mm\n")
        hit = [f for f in got if f.rule == "m-unknown-class"]
        self.assertEqual(len(hit), 1)
        self.assertIn("Assembly", hit[0].message)


class ParentOnCabinet(unittest.TestCase):
    def hits(self, text):
        return [f for f in lint(text) if f.rule == "m-parent-on-cabinet"]

    def test_flagged_in_assembly_if(self):
        got = self.hits("For Each CAB Assembly\nIf :DX > 900mm Then\nX = 1mm\nEnd If\n")
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0].severity, "hint")
        self.assertEqual(got[0].line, 2)
        self.assertIn("':DX'", got[0].message)

    def test_flagged_in_assembly_while(self):
        self.assertEqual(len(self.hits(
            "For Each CAB Assembly\nWhile :Y < 5mm Do\nX = 1mm\nEnd While\n")), 1)

    def test_not_flagged_for_part(self):
        self.assertEqual(self.hits("For Each DOR Part\nIf :DX > 900mm Then\nX = 1mm\nEnd If\n"), [])

    def test_not_flagged_for_assignment(self):
        self.assertEqual(self.hits("For Each CAB Assembly\nSTRIP.DX = :DX / 2\n"), [])

    def test_not_flagged_for_grandparent_or_qualified(self):
        for cond in ("::DX > 1", "Cab.Face:DX > 1", "_M:SchedID > 1", "(A):DX > 1"):
            self.assertEqual(self.hits("For Each CAB Assembly\nIf %s Then\nX = 1mm\nEnd If\n" % cond), [], cond)

    def test_class_resets_at_next_for_each(self):
        text = ("For Each CAB Assembly\nX = 1mm\nFor Each DOR Part\n"
                "If :DX > 1mm Then\nX = 1mm\nEnd If\n")
        self.assertEqual(self.hits(text), [])


if __name__ == "__main__":
    unittest.main()
