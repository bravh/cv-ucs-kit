"""Tests for the UCS:JS linter (tools/cvucs/lint_js.py)."""
import os
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parent
sys.path.insert(0, str(KIT / "tools"))

from cvucs import lint_common, lint_js  # noqa: E402
from cvucs.known import Known  # noqa: E402

ASSEMBLY = {"NAME", "DESC", "COMMENT", "CLASS", "TYPE", "X", "Y", "Z", "DX", "DY", "DZ", "AX", "AY", "AZ",
            "QTY", "VISIBLE", "BAND", "REPT", "SPCNG", "_EDGWP", "TOOLID", "IJNT", "IJLOCAL", "_CONNID",
            "AddCAD", "RemoveCAD", "CreateChild", "Evaluate", "EvaluateCondition", "FormatText",
            "GetChildren", "GetDescendants", "GetFirstChild", "GetNextSibling", "GetParameterValue",
            "GetParent", "GetShape", "SetShape", "HasParameter", "ModifyParameter", "QueryID",
            "RemoveParameter", "SetParameter", "SetMaterial", "FindAssembly"}
SYSTEM = {"Alert", "CopyToClipboard", "CreateObject"}
MATH = {"Imperial", "Metric", "isEQ", "isZero", "Epsilon"}
STRING = {"FieldString", "isEQ", "isEQN", "isEQWC"}
SHAPE = {"AddLine", "AddArc3Pt", "AddArcRad", "Boolean", "Check", "GetSideType", "SetSideType",
         "Parse", "Reset", "ToXML", "Axis", "Closed", "Count"}
CONSTS = {"VAL_MEASUREMENT", "VAL_INTEGER", "VAL_BOOL", "OBJ_ROUTE", "OBJ_DADO", "OBJ_HARDWARE",
          "AXIS_XY", "AXIS_XZ", "PARMOD_DESC", "PARMOD_STYLE", "PARSTYLE_ATTRIBUTE", "ASM_CLASS_BASE",
          "ID_PULLSCHEDULE", "CAD_LT_SOLID"}


class Stub(object):
    """Minimal stand-in for cvucs.known.Known with per-object member sets."""

    def __init__(self, with_objects=True, members=None, constants=CONSTS):
        self.js_objects = ({"Assembly": ASSEMBLY, "_cvSystem": SYSTEM, "_cvMath": MATH,
                            "_cvString": STRING, "Shape": SHAPE} if with_objects else {})
        self.js_members = set(members if members is not None else
                              (ASSEMBLY | SYSTEM | MATH | STRING | SHAPE))
        self.js_globals = {"Imperial", "Metric", "alert"}
        self.js_constants = set(constants)
        self.value_types = {"meas", "int", "bool", "text"}


STUB = Stub()


def lint(text, known=STUB):
    return lint_js.lint_js(text, known)


def rules(text, known=STUB):
    return [f.rule for f in lint(text, known)]


def find(text, rule, known=STUB):
    return [f for f in lint(text, known) if f.rule == rule]


class LintJsTests(unittest.TestCase):

    def test_m_syntax_in_js_is_error(self):
        for src, frag in (("For Each AS Part\n_this.DX = 1;", "For Each"),
                          ("if (_this.DX > 1) {\n}\nEnd If\n_this.DY = 1;", "End If"),
                          ("if (_this.DX > 1) Then\n_this.DY = 1;", "Then"),
                          ("Width<meas> = 5;\n_this.DX = 1;", "<meas>"),
                          ("Dim H As New Hardware\n_this.DX = 1;", "Dim")):
            with self.subTest(src=src):
                f = find(src, "js-ucs-m-syntax")
                self.assertTrue(f, src)
                self.assertEqual(f[0].severity, "error")
                self.assertIn(frag, f[0].message)

    def test_m_syntax_not_triggered_by_valid_js(self):
        src = ("// for each item below\nvar a = [1,2];\nfor (var i = 0; i < a.length; i++) {}\n"
               "p.then(function(x){});\nvar t = x < y && z > 1;\nvar s = 'End If Then';\n_this.DX = 1;")
        self.assertEqual(find(src, "js-ucs-m-syntax"), [])

    def test_unbalanced_brackets(self):
        f = find("if (_this.DX > 1) {\n  _this.DY = 1;\n", "js-unbalanced")
        self.assertEqual(len(f), 1)
        self.assertEqual((f[0].severity, f[0].line, f[0].col), ("error", 1, 19))
        f = find("_this.DY = 1;\n}\n", "js-unbalanced")
        self.assertEqual((f[0].line, f[0].col), (2, 1))
        self.assertIn("Stray", f[0].message)
        f = find("var a = [1, 2);\n_this.DX = 1;", "js-unbalanced")
        self.assertTrue(f)
        self.assertEqual(find("function f(a) { return [a, (a)]; }\n_this.DX = 1;", "js-unbalanced"), [])

    def test_unterminated_string(self):
        f = find("_this.DX = 1;\nvar s = 'abc;\n", "js-unterminated")
        self.assertEqual(len(f), 1)
        self.assertEqual((f[0].severity, f[0].line, f[0].col), ("error", 2, 9))
        self.assertTrue(find("_this.DX = 1;\n/* open\n", "js-unterminated"))
        self.assertTrue(find("_this.DX = 1;\nvar t = `abc ${1+1}\n", "js-unterminated"))
        # the recovery after an unterminated string must not cascade into other errors
        self.assertEqual(rules("_this.DX = 1;\nvar s = 'abc;\n_this.DY = 2;\n"), ["js-unterminated"])

    def test_unknown_method_warns_with_suggestion(self):
        f = find("var w = _this.GetParamValue('DX');", "js-unknown-member")
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0].severity, "warning")
        self.assertIn("GetParameterValue", f[0].suggestions)
        self.assertIn("GetParameterValue", f[0].message)
        self.assertEqual((f[0].line, f[0].col), (1, 15))
        f = find("var a = _cvMath.Imperail(5);", "js-unknown-member")
        self.assertIn("Imperial", f[0].suggestions)
        f = find("_cvSystem.Message('x');", "js-unknown-member")
        self.assertEqual(len(f), 1)

    def test_unknown_property_read_and_write_warn(self):
        # parameters are NOT properties (help: the runtime has no concept of parameters)
        for src in ("var w = _this.MyParam;", "_this.MY_PARAM = 5;", "var w = _cab.Width;"):
            with self.subTest(src=src):
                f = find(src, "js-unknown-member")
                self.assertEqual(len(f), 1)
                self.assertIn("GetParameterValue", f[0].message)

    def test_wrong_case_member(self):
        f = find("_this.dx = 5;", "js-wrong-case")
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0].suggestions, ["DX"])
        self.assertEqual(f[0].severity, "warning")
        f = find("var v = _this.getparametervalue('DX');", "js-wrong-case")
        self.assertEqual(f[0].suggestions, ["GetParameterValue"])
        self.assertEqual(find("_this.dx = 5;", "js-unknown-member"), [])
        self.assertTrue(find("_this.Dx = 5;", "js-wrong-case"))

    def test_correct_members_clean(self):
        src = ("_this.DX = _cab.DY;\nvar v = _this.GetParameterValue('A');\n_this.SetParameter('A', 1, VAL_INTEGER);\n"
               "alert(_cvMath.Imperial(5));\nvar o = {a: _this};\nx._this.foo();\n")
        self.assertEqual([f for f in lint(src) if f.severity != "hint"], [])

    def test_unknown_constant(self):
        f = find("_this.SetParameter('A', 1, VAL_MEASURMENT);", "js-unknown-constant")
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0].severity, "warning")
        self.assertIn("VAL_MEASUREMENT", f[0].suggestions)
        f = find("_this.RemoveCAD(AXIS_XYZ);", "js-unknown-constant")
        self.assertIn("AXIS_XY", f[0].suggestions)
        # no known group prefix, so not checked
        self.assertEqual(find("var x = MY_LIMIT + EPS; _this.DX = x;", "js-unknown-constant"), [])
        # known constants are fine
        self.assertEqual(find("_this.CreateChild(OBJ_DADO, 'A');", "js-unknown-constant"), [])

    def test_declared_constant_not_flagged(self):
        for src in ("var OBJ_MINE = 1;\n_this.DX = OBJ_MINE;",
                    "const VAL_FOO = 2; _this.DX = VAL_FOO;",
                    "function f(ID_X) { return ID_X; }\n_this.DX = f(1);",
                    "ID_COUNTER = 3;\n_this.DX = ID_COUNTER;",
                    "var a = 1, CAD_B = 2;\n_this.DX = CAD_B;",
                    "var o = { OBJ_KEY: 1 };\n_this.DX = o.OBJ_KEY;",
                    "let f = (ASM_P) => ASM_P;\n_this.DX = f(1);"):
            with self.subTest(src=src):
                self.assertEqual(find(src, "js-unknown-constant"), [], src)

    def test_addcad_without_removecad_hint(self):
        f = find("var t = _cvSystem.CreateObject('cvTextBox');\n_this.AddCAD(AXIS_XY, t);", "js-addcad-no-removecad")
        self.assertEqual(len(f), 1)
        self.assertEqual((f[0].severity, f[0].line), ("hint", 2))
        self.assertTrue(f[0].message.rstrip().endswith("?"))
        # RemoveCAD only AFTER the AddCAD does not help
        self.assertTrue(find("_this.AddCAD(AXIS_XY, t);\n_this.RemoveCAD(AXIS_XY);", "js-addcad-no-removecad"))

    def test_addcad_with_removecad_clean(self):
        src = "_this.RemoveCAD(AXIS_XY);\n_this.AddCAD(AXIS_XY, a);\n_this.AddCAD(AXIS_XY, b);"
        self.assertEqual(find(src, "js-addcad-no-removecad"), [])

    def test_mm_literal_hint(self):
        f = find("_this.DX = 600;", "js-mm-literal")
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0].severity, "hint")
        self.assertIn("Imperial(600)", f[0].message)
        self.assertEqual(len(find("var d = _this.CreateChild(OBJ_DADO, 'D');\nd.Y = -50;\n", "js-mm-literal")), 1)
        f = find("_this.SetParameter('OFFSET', 120, VAL_MEASUREMENT);", "js-mm-literal")
        self.assertEqual(len(f), 1)
        self.assertEqual(find("_this.SetParameter('QTY', 120, VAL_INTEGER);", "js-mm-literal"), [])
        self.assertEqual(find("_this.DX = 5;\n_this.DY = 20;\n_this.DZ = 0.75;", "js-mm-literal"), [])

    def test_imperial_wrapped_clean(self):
        src = ("_this.DX = Imperial(600);\n_this.Y = Imperial(-50);\n"
               "_this.SetParameter('OFFSET', Imperial(120), VAL_MEASUREMENT);\n"
               "_this.DY = 600 / 25.4;\n_this.DZ = 18 * 25.4 / 25.4;\n")
        self.assertEqual(find(src, "js-mm-literal"), [])

    def test_net_list_hint(self):
        f = find("for (var i = 0; i < _this.GetChildren().length; i++) {}", "js-net-list")
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0].severity, "hint")
        self.assertIn(".Count", f[0].message)
        self.assertIn(".Item(", f[0].message)
        self.assertTrue(find("_this.GetDescendants('AS').forEach(function(a) {});", "js-net-list"))
        self.assertTrue(find("var first = _this.GetChildren()[0];", "js-net-list"))
        self.assertTrue(find("for (var c of _this.GetChildren()) { }", "js-net-list"))
        # through a variable assigned only from the list call
        src = "var kids = _this.GetChildren('AS|FS');\nfor (var i = 0; i < kids.length; i++) {}\n"
        self.assertEqual(len(find(src, "js-net-list")), 1)
        # the correct form and a converted array are clean
        self.assertEqual(find("var k = _this.GetChildren();\nfor (var i = 0; i < k.Count; i++) { var c = k.Item(i); }",
                              "js-net-list"), [])
        src = "var k = _this.GetChildren();\nk = toArray(k);\nvar n = k.length;\n"
        self.assertEqual(find(src, "js-net-list"), [])

    def test_comments_and_strings_ignored(self):
        src = ("// _this.GetParamValue('x'); VAL_MEASURMENT End If\n"
               "/* _this.dx = 600; _this.Foo(); For Each AS Part ( */\n"
               "var a = '_this.GetParamValue(( VAL_MEASURMENT';\n"
               "var b = \"_this.dx = 600; /* {\";\n"
               "var c = `_this.GetParamValue(${1 + 1}) OBJ_NOPE {`;\n"
               "_this.DX = Imperial(1);\n")
        self.assertEqual(lint(src), [])

    def test_regex_literal_does_not_break_tokenizer(self):
        src = ("var re = /[(\\/'\"]+/g;\nvar s = 'a/b'.replace(/\\//g, '-');\n"
               "var q = 4 / 2 / 1;\nif (/x{2}/.test(s)) { _this.DX = q; }\n"
               "var t = s.split(/\\s*,\\s*/);\n")
        self.assertEqual(lint(src), [])
        toks, probs, _c = lint_js.tokenize("x = /a(b/.test(y);")
        self.assertEqual([t.kind for t in toks][:3], ["id", "punct", "regex"])
        self.assertEqual(probs, [])

    def test_top_level_return_clean(self):
        src = "var x = _this.GetParameterValue('A');\nif (x == null) return;\n_this.DX = 1;\nreturn;\n"
        self.assertEqual(lint(src), [])

    def test_hebrew_in_strings_and_comments_clean(self):
        src = ("// הרחקות פלסטיק _this.Foo(\n"
               "var שם = 'שלום _this.dx';\n"
               "_this.ModifyParameter('_offset', PARMOD_DESC, \"היסט חריצים\");\n"
               "_this.DX = Imperial(5);\n")
        self.assertEqual(lint(src), [])
        f = find("// שלום\nvar a = 'שלום'; _this.Foo(1);", "js-unknown-member")
        self.assertEqual((f[0].line, f[0].col), (2, 23))

    def test_empty_known_sets_skip_name_checks(self):
        empty = Stub(with_objects=False, members=set(), constants=set())
        src = "_this.GetParamValue('x');\n_this.dx = 5;\n_this.RemoveCAD(AXIS_NOPE);\nvar s = VAL_MEASURMENT;\n"
        self.assertEqual([r for r in rules(src, empty) if r.startswith(("js-unknown", "js-wrong"))], [])
        # but structural rules still run
        self.assertTrue(find("if (a {", "js-unbalanced", empty))
        # the flat js_members set (no per-object sets) is used for all objects
        flat = Stub(with_objects=False)
        self.assertTrue(find("_this.GetParamValue('x');", "js-unknown-member", flat))

    def test_unknown_shape_member(self):
        src = ("var s = _cvSystem.CreateObject('cvShape');\ns.AddLines(0, 0, 1, 1);\ns.AddLine(0, 0, 1, 1);\n"
               "var g = _this.GetShape();\ng.boolean('sub', s);\n_this.SetShape(AXIS_XY, g);\n")
        f = find(src, "js-unknown-shape-member")
        self.assertEqual([x.line for x in f], [2, 5])
        self.assertEqual(f[0].severity, "warning")
        self.assertIn("AddLine", f[0].suggestions)
        # a variable that is later reassigned to something else is not tracked
        src = "var s = _cvSystem.CreateObject('cvShape');\ns = other();\ns.Whatever();\n_this.DX = 1;"
        self.assertEqual(find(src, "js-unknown-shape-member"), [])

    def test_hardware_on_operation(self):
        src = "// Applies to: LEFHBORE operation\nvar h = _this.CreateChild(OBJ_HARDWARE, 'S', 'x');\n"
        self.assertEqual(len(find(src, "js-hardware-on-operation")), 1)
        src = "// Applies to: part\nvar h = _this.CreateChild(OBJ_HARDWARE, 'S', 'x');\n"
        self.assertEqual(find(src, "js-hardware-on-operation"), [])
        src = "// Applies to: operation\nvar h = _this.GetParent().CreateChild(OBJ_HARDWARE, 'S', 'x');\n"
        self.assertEqual(find(src, "js-hardware-on-operation"), [])

    def test_no_cv_object_hint(self):
        f = find("var a = 1;\nalert('x');\n", "js-no-cv-object")
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0].severity, "hint")
        self.assertEqual(find("var a = _cab.NAME;", "js-no-cv-object"), [])
        self.assertEqual(find("// only a comment\n", "js-no-cv-object"), [])

    def test_seeded_bad_scripts(self):
        known = Known.from_data()
        files = sorted((HERE / "bad").glob("js_*.ucs"))
        self.assertGreaterEqual(len(files), 15)
        for p in files:
            with self.subTest(file=p.name):
                text = lint_common.read_script(p)
                m = re.match(r"//\s*expect:\s*(\S+)", text)
                self.assertTrue(m, "%s: first line must be '// expect: <rule-id>'" % p.name)
                got = {f.rule for f in lint_js.lint_js(text, known)}
                self.assertEqual(got, {m.group(1)}, p.name)
                self.assertEqual(lint_common.detect_language(text), "js", p.name)

    def test_findings_have_positions(self):
        src = ("For Each AS Part\nif (a {\nvar s = 'x;\n_this.GetParamValue(1);\n_this.dx = 600;\n"
               "var k = _this.GetChildren().length;\nvar c = VAL_MEASURMENT;\n_this.AddCAD(AXIS_XY, t);\n")
        found = lint(src)
        self.assertGreaterEqual(len({f.rule for f in found}), 7)
        lines = src.split("\n")
        for f in found:
            self.assertIsInstance(f.line, int)
            self.assertIsInstance(f.col, int)
            self.assertGreaterEqual(f.line, 1)
            self.assertGreaterEqual(f.col, 1)
            self.assertLessEqual(f.line, len(lines))
            self.assertIn(f.severity, ("error", "warning", "hint"))
            self.assertTrue(f.message)
            self.assertIsInstance(f.suggestions, list)
        self.assertEqual([(f.line, f.col) for f in found], sorted((f.line, f.col) for f in found))

    def test_real_known_data(self):
        known = Known.from_data()
        f = find("_this.GetParamValue('DX');", "js-unknown-member", known)
        self.assertEqual(len(f), 1)
        self.assertIn("GetParameterValue", f[0].suggestions)
        self.assertTrue(find("_cvMath.Imperail(1);", "js-unknown-member", known))
        self.assertTrue(find("_this.dx = 1;", "js-wrong-case", known))
        f = find("_this.SetParameter('A', 1, VAL_MEASURMENT);", "js-unknown-constant", known)
        self.assertIn("VAL_MEASUREMENT", f[0].suggestions)
        self.assertEqual([x for x in lint("_this.DX = Imperial(1);\n_cab.GetParent();", known)], [])

    def test_detect_language(self):
        m_snippets = [
            "For Each AS|FS Part\nIf Cab.DX > 30 Then\n  DY += 10\nEnd If\n",
            ";UCS:M\nFor Each DOR Door\nWidth<meas> = 5mm\n",
            "Dim H As New Hardware\n;make a screw\nH.Name<text> = 'S'\n",
        ]
        js_snippets = [
            "_this.DX = 5;\nif (_cab.DX > 30) {\n  _this.DY += 10;\n}\n",
            "var length = _this.GetParameterValue('DY');\nfunction f(a) { return a * 2; }\n_this.DX = f(length);\n",
            "// For Each AS|FS Part\n// For Each is not in code in a JS UCS: the target is set in the dialog.\n"
            "// For Each object the UCS runs once.\n// Adjust shelf width. End If is not used; Then neither.\n"
            "const k = 2;\nif (_cab.TYPE == ASM_TYPE_STANDARD) {\n  _this.DY += k;\n}\n",
        ]
        for s in m_snippets:
            with self.subTest(kind="m", src=s[:30]):
                self.assertEqual(lint_common.detect_language(s), "m")
        for s in js_snippets:
            with self.subTest(kind="js", src=s[:30]):
                self.assertEqual(lint_common.detect_language(s), "js")


class ImpIsTheMacroName(unittest.TestCase):
    def rules(self, src):
        return [f.rule for f in lint_js.lint_js(src, Stub())]

    def test_imp_call_is_flagged(self):
        self.assertIn("js-ucs-m-syntax", self.rules("_this.DY = Imp(3);\n"))

    def test_imperial_and_own_helper_are_accepted(self):
        self.assertNotIn("js-ucs-m-syntax", self.rules("_this.DY = Imperial(3);\n"))
        own = "function Imp(x) { return x / 25.4; }\n_this.DY = _this.DY - Imp(3);\n"
        self.assertNotIn("js-ucs-m-syntax", self.rules(own))


if __name__ == "__main__":
    unittest.main()
