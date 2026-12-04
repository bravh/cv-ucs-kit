"""Linter for JavaScript Cabinet Vision UCS scripts (UCS:JS).

A hand-written tokenizer (comments, strings, template literals and regex literals
are skipped, line/col kept) feeds token-pattern rules. There is no JS parse, so
every rule is a pattern: errors only for what can never be right, warnings for
unknown names, hints for things that are probably (not certainly) mistakes.

Rule ids
  errors   js-ucs-m-syntax  js-unbalanced  js-unterminated
  warnings js-unknown-member  js-wrong-case  js-unknown-constant  js-unknown-shape-member
  hints    js-addcad-no-removecad  js-mm-literal  js-net-list  js-hardware-on-operation
           js-no-cv-object

Name checks (members, constants) are skipped when the matching known set is empty.
Parameters are NOT properties of the CV objects (help: "the JavaScript runtime has no
concept of parameters"), so an unknown ``_this.Whatever`` warns for reads and writes.
"""
from __future__ import annotations

import bisect
import re
from collections import namedtuple
from typing import Dict, List, Optional, Set

from .lint_common import Finding
from .search import nearest

Tok = namedtuple("Tok", "kind text line col pos end")

# --------------------------------------------------------------------------- tokenizer

_NUM = re.compile(
    r"0[xX][0-9a-fA-F_]+n?|0[bB][01_]+n?|0[oO][0-7_]+n?"
    r"|(?:\d[\d_]*(?:\.[\d_]*)?|\.\d[\d_]*)(?:[eE][+-]?\d+)?n?")
_IDENT = re.compile(r"(?:[^\W\d]|\$)(?:\w|\$)*")
_OPS = re.compile(
    r">>>=|\.\.\.|===|!==|\*\*=|<<=|>>=|>>>|&&=|\|\|=|\?\?=|=>|==|!=|<=|>=|&&|\|\||\?\?|\?\.(?!\d)"
    r"|\+\+|--|\+=|-=|\*=|/=|%=|&=|\|=|\^=|\*\*|<<|>>")
_REGEX_AFTER_WORD = {"return", "typeof", "case", "in", "of", "new", "delete", "void", "throw",
                     "else", "do", "instanceof", "yield", "await"}
_OPEN = {"(": ")", "[": "]", "{": "}"}
_CLOSE = {")": "(", "]": "[", "}": "{"}


def tokenize(text: str):
    """Return (tokens, problems, comments).

    tokens: list of Tok (kinds id num str tpl regex punct); comments are skipped.
    problems: [(rule, line, col, message)] for unterminated literals.
    comments: [(pos, text)] of every comment, for header-comment checks.
    """
    n = len(text)
    nl = [m.start() for m in re.finditer("\n", text)]

    def lc(p):
        k = bisect.bisect_left(nl, p)
        return k + 1, p - (nl[k - 1] + 1 if k else 0) + 1

    toks: List[Tok] = []
    probs = []
    comments = []

    def add(kind, i, j):
        ln, col = lc(i)
        toks.append(Tok(kind, text[i:j], ln, col, i, j))

    def skip_string(j):
        """text[j] is a quote; return index after the closing quote, or -1."""
        q = text[j]
        j += 1
        while j < n:
            c = text[j]
            if c == "\\":
                j += 2
            elif c == q:
                return j + 1
            elif c == "\n":
                return -1
            else:
                j += 1
        return -1

    def skip_template(j):
        """text[j] is a backtick; return index after the closing one, or -1."""
        j += 1
        while j < n:
            c = text[j]
            if c == "\\":
                j += 2
            elif c == "`":
                return j + 1
            elif c == "$" and text.startswith("${", j):
                j = skip_braces(j + 2)
                if j < 0:
                    return -1
            else:
                j += 1
        return -1

    def skip_braces(j):
        depth = 1
        while j < n:
            c = text[j]
            if c in "'\"":
                e = skip_string(j)
                j = e if e > 0 else j + 1
            elif c == "`":
                e = skip_template(j)
                if e < 0:
                    return -1
                j = e
            elif text.startswith("//", j):
                e = text.find("\n", j)
                j = n if e < 0 else e
            elif text.startswith("/*", j):
                e = text.find("*/", j + 2)
                j = n if e < 0 else e + 2
            elif c == "{":
                depth += 1
                j += 1
            elif c == "}":
                depth -= 1
                j += 1
                if depth == 0:
                    return j
            else:
                j += 1
        return -1

    def regex_allowed():
        if not toks:
            return True
        last = toks[-1]
        if last.kind == "punct":
            return last.text not in (")", "]")
        if last.kind == "id":
            return last.text in _REGEX_AFTER_WORD
        return False

    def skip_regex(j):
        j += 1
        in_class = False
        while j < n:
            c = text[j]
            if c == "\n":
                return -1
            if c == "\\":
                j += 2
                continue
            if c == "[":
                in_class = True
            elif c == "]":
                in_class = False
            elif c == "/" and not in_class:
                j += 1
                while j < n and (text[j].isalpha()):
                    j += 1
                return j
            j += 1
        return -1

    i = 0
    while i < n:
        c = text[i]
        if c == "\n" or c.isspace() or c == "﻿":
            i += 1
            continue
        if c == "/" and text.startswith("//", i):
            e = text.find("\n", i)
            e = n if e < 0 else e
            comments.append((i, text[i:e]))
            i = e
            continue
        if c == "/" and text.startswith("/*", i):
            e = text.find("*/", i + 2)
            if e < 0:
                ln, col = lc(i)
                probs.append(("js-unterminated", ln, col,
                              "Unterminated block comment: '/*' is never closed with '*/'."))
                comments.append((i, text[i:]))
                i = n
            else:
                comments.append((i, text[i:e + 2]))
                i = e + 2
            continue
        if c in "'\"":
            e = skip_string(i)
            if e < 0:
                ln, col = lc(i)
                probs.append(("js-unterminated", ln, col,
                              "Unterminated string: the closing %s is missing before the end of the line." % c))
                e = text.find("\n", i)
                e = n if e < 0 else e
            add("str", i, e)
            i = e
            continue
        if c == "`":
            e = skip_template(i)
            if e < 0:
                ln, col = lc(i)
                probs.append(("js-unterminated", ln, col,
                              "Unterminated template literal: the closing backtick is missing."))
                e = n
            add("tpl", i, e)
            i = e
            continue
        if c == "/" and regex_allowed():
            e = skip_regex(i)
            if e > 0:
                add("regex", i, e)
                i = e
                continue
        if c.isdigit() or (c == "." and i + 1 < n and text[i + 1].isdigit()):
            m = _NUM.match(text, i)
            if m and m.end() > i:
                add("num", i, m.end())
                i = m.end()
                continue
        m = _IDENT.match(text, i)
        if m:
            add("id", i, m.end())
            i = m.end()
            continue
        m = _OPS.match(text, i)
        if m:
            add("punct", i, m.end())
            i = m.end()
            continue
        add("punct", i, i + 1)
        i += 1
    return toks, probs, comments


# --------------------------------------------------------------------------- helpers

OBJ_KINDS = {"_this": "Assembly", "_cab": "Assembly", "_cvSystem": "_cvSystem",
             "_cvMath": "_cvMath", "_cvString": "_cvString"}
# members every host (.NET) / JS object answers to; not worth a warning
COMMON_MEMBERS = {"toString", "valueOf", "hasOwnProperty", "constructor", "isPrototypeOf",
                  "ToString", "Equals", "GetHashCode"}
CONST_PREFIX = re.compile(r"^(?:VAL|OBJ|AXIS|PARMOD|PARSTYLE|ASM|CAD|ID|TOP_SIDE|DOOR_SIDE)_\w+$")
ARRAY_MEMBERS = {"length", "forEach", "map", "filter", "reduce", "some", "every", "indexOf", "slice",
                 "splice", "push", "pop", "shift", "join", "concat", "find", "findIndex", "includes",
                 "sort", "reverse", "flatMap", "at"}
DEFAULT_VALUE_TYPES = {"meas", "int", "bool", "text", "deg", "dec", "style", "desc", "val", "crncy",
                       "lst", "rad", "long", "double", "date"}
POS_PROPS = {"X", "Y", "Z", "DX", "DY", "DZ"}
GRAB = {"GetChildren", "GetDescendants"}
SHAPE_HELP = ("Shape members: AddLine, AddArc3Pt, AddArcRad, Boolean, Check, GetSideType, "
              "SetSideType, Parse, Reset, ToXML, Axis, Closed, Count.")

_objsets_cache: Dict[int, Optional[dict]] = {}


def _object_sets(known) -> Dict[str, Set[str]]:
    """Per-object member sets {"Assembly": {...}, "_cvMath": {...}, "Shape": {...}}.

    Order of preference: known.js_objects (dict name -> set); for the real Known, the
    per-object data from js_api.json; otherwise the flat known.js_members for every
    object (stubs); otherwise {} which disables the member rules.
    """
    objs = getattr(known, "js_objects", None)
    if isinstance(objs, dict) and objs:
        return {k: set(v) for k, v in objs.items()}
    try:
        from .known import Known
        real = isinstance(known, Known)
    except Exception:  # pragma: no cover
        real = False
    if real:
        key = id(known)
        if key not in _objsets_cache:
            try:
                from . import store
                doc = store.load_optional("js_api")
                out = {}
                for name, obj in (doc.get("objects") or {}).items():
                    s = set()
                    for p in obj.get("properties", []) or []:
                        if p.get("name"):
                            s.add(p["name"])
                    for m in obj.get("methods", []) or []:
                        if m.get("name"):
                            s.add(m["name"])
                    out[name] = s
                _objsets_cache[key] = out
            except Exception:
                _objsets_cache[key] = {}
        if _objsets_cache[key]:
            return _objsets_cache[key]
    flat = set(getattr(known, "js_members", None) or ())
    if flat:
        return {k: flat for k in ("Assembly", "_cvSystem", "_cvMath", "_cvString")}
    return {}


def _num_value(t: Tok) -> Optional[float]:
    s = t.text.replace("_", "").rstrip("n")
    try:
        if s[:2].lower() in ("0x", "0b", "0o"):
            return float(int(s, 0))
        return float(s)
    except ValueError:
        return None


class _Ctx(object):
    def __init__(self, toks):
        self.toks = toks
        self.n = len(toks)
        self.match = {}          # index of opener/closer -> index of its partner
        stack = []
        for i, t in enumerate(toks):
            if t.kind != "punct":
                continue
            if t.text in _OPEN:
                stack.append(i)
            elif t.text in _CLOSE and stack and toks[stack[-1]].text == _CLOSE[t.text]:
                j = stack.pop()
                self.match[i] = j
                self.match[j] = i

    def at(self, i):
        return self.toks[i] if 0 <= i < self.n else None

    def txt(self, i):
        t = self.at(i)
        return t.text if t is not None else ""

    def is_member(self, i):
        return self.txt(i - 1) in (".", "?.")

    def stmt_end(self, i):
        """True if token i (the one after an expression) ends the statement."""
        t = self.at(i)
        if t is None:
            return True
        if t.text in (";", ")", ",", "}", "]"):
            return True
        p = self.at(i - 1)
        return p is not None and t.line > p.line and t.text not in (".", "?.", "[", "(", "+", "-", "*", "/", "?", ":")

    def args(self, open_i):
        """Split the call arguments at toks[open_i] == '(' into lists of tokens."""
        close = self.match.get(open_i)
        if close is None:
            return None
        out, cur, depth = [], [], 0
        for k in range(open_i + 1, close):
            t = self.toks[k]
            if t.kind == "punct" and t.text in _OPEN:
                depth += 1
            elif t.kind == "punct" and t.text in _CLOSE:
                depth -= 1
            if depth == 0 and t.kind == "punct" and t.text == ",":
                out.append(cur)
                cur = []
            else:
                cur.append(t)
        if cur or out:
            out.append(cur)
        return out


def _collect_declared(cx: _Ctx) -> Set[str]:
    """Names the script itself declares: var/let/const, functions and params, catch, class,
    arrow params and plain assignment targets."""
    toks, n = cx.toks, cx.n
    declared = set()

    def params_between(open_i):
        close = cx.match.get(open_i)
        if close is None:
            return
        depth = 0
        for k in range(open_i + 1, close):
            t = toks[k]
            if t.kind == "punct" and t.text in _OPEN:
                depth += 1
            elif t.kind == "punct" and t.text in _CLOSE:
                depth -= 1
            elif t.kind == "id" and depth == 0 and cx.txt(k - 1) in ("(", ",", "..."):
                declared.add(t.text)

    for i, t in enumerate(toks):
        if t.kind == "id" and not cx.is_member(i):
            if t.text in ("var", "let", "const"):
                j = i + 1
                while j < n:
                    tj = toks[j]
                    if tj.kind == "id":
                        declared.add(tj.text)
                        j += 1
                    elif tj.text in ("[", "{") and j in cx.match:
                        for k in range(j + 1, cx.match[j]):
                            if toks[k].kind == "id":
                                declared.add(toks[k].text)
                        j = cx.match[j] + 1
                    else:
                        break
                    depth = 0
                    while j < n:
                        tk = toks[j]
                        if tk.kind == "punct" and tk.text in _OPEN:
                            depth += 1
                        elif tk.kind == "punct" and tk.text in _CLOSE:
                            if depth == 0:
                                break
                            depth -= 1
                        elif depth == 0 and tk.text in (",", ";"):
                            break
                        elif depth == 0 and tk.line > toks[j - 1].line and toks[j - 1].text not in (
                                ",", "=", "+", "-", "*", "/", "%", "&&", "||", "?", ":", "(", "[", "{", "."):
                            if tk.text not in (".", "+", "-", "*", "/", "?", ":", "&&", "||", "(", "["):
                                break
                        j += 1
                    if cx.txt(j) == ",":
                        j += 1
                        continue
                    break
            elif t.text == "function":
                j = i + 1
                if cx.txt(j) == "*":
                    j += 1
                if cx.at(j) is not None and toks[j].kind == "id":
                    declared.add(toks[j].text)
                    j += 1
                if cx.txt(j) == "(":
                    params_between(j)
            elif t.text == "catch" and cx.txt(i + 1) == "(" and cx.at(i + 2) is not None:
                declared.add(toks[i + 2].text)
            elif t.text == "class" and cx.at(i + 1) is not None and toks[i + 1].kind == "id":
                declared.add(toks[i + 1].text)
        elif t.text == "=>":
            prev = cx.at(i - 1)
            if prev is not None and prev.kind == "id":
                declared.add(prev.text)
            elif prev is not None and prev.text == ")" and (i - 1) in cx.match:
                params_between(cx.match[i - 1])
        elif t.text == "=" and i > 0 and toks[i - 1].kind == "id" and not cx.is_member(i - 1):
            declared.add(toks[i - 1].text)
    return declared


# --------------------------------------------------------------------------- rules

def lint_js(text: str, known) -> List[Finding]:
    """Lint a UCS:JS script; returns Findings sorted by position."""
    out: List[Finding] = []
    toks, probs, comments = tokenize(text)
    for rule, ln, col, msg in probs:
        out.append(Finding("error", rule, ln, col, msg, []))

    def F(sev, rule, t_or_pos, msg, sugg=None):
        if isinstance(t_or_pos, Tok):
            ln, col = t_or_pos.line, t_or_pos.col
        else:
            ln, col = t_or_pos
        out.append(Finding(sev, rule, ln, col, msg, list(sugg or [])))

    cx = _Ctx(toks)
    _rule_brackets(toks, F)
    _rule_m_syntax(cx, known, F)
    if toks:
        declared = _collect_declared(cx)
        sets = _object_sets(known)
        _rule_members(cx, declared, sets, F)
        _rule_shape_members(cx, sets, F)
        _rule_constants(cx, declared, known, F)
        _rule_addcad(cx, F)
        _rule_mm_literal(cx, F)
        _rule_net_list(cx, F)
        _rule_hardware(cx, text, comments, F)
        header = "\n".join(c for p, c in comments if p < toks[0].pos)
        if not any(t.kind == "id" and t.text in ("_this", "_cab") for t in toks) \
                and "library" not in header.lower():
            F("hint", "js-no-cv-object", (1, 1),
              "Does this script ever touch Cabinet Vision? It never references _this or _cab, "
              "so it cannot change or read any object (a JavaScript library script is the exception).")
    out.sort(key=lambda f: (f.line, f.col, f.rule))
    return out


def _rule_brackets(toks, F):
    stack = []
    for t in toks:
        if t.kind != "punct":
            continue
        if t.text in _OPEN:
            stack.append(t)
        elif t.text in _CLOSE:
            if stack and stack[-1].text == _CLOSE[t.text]:
                stack.pop()
            elif stack:
                top = stack[-1]
                F("error", "js-unbalanced", t,
                  "Mismatched '%s': the innermost open bracket is '%s' at line %d, col %d, "
                  "which needs '%s'." % (t.text, top.text, top.line, top.col, _OPEN[top.text]))
            else:
                F("error", "js-unbalanced", t,
                  "Stray '%s' with no matching '%s'." % (t.text, _CLOSE[t.text]))
    for t in stack:
        F("error", "js-unbalanced", t,
          "'%s' is never closed; add the matching '%s'." % (t.text, _OPEN[t.text]))


def _rule_m_syntax(cx, known, F):
    toks, n = cx.toks, cx.n
    vtypes = set(getattr(known, "value_types", None) or ()) or DEFAULT_VALUE_TYPES
    count = 0
    cap = 10

    def emit(t, msg):
        nonlocal count
        count += 1
        if count <= cap:
            F("error", "js-ucs-m-syntax", t, msg)

    # a script may define its own helper called Imp
    own_imp = any(t.text == "Imp" and i > 0 and toks[i - 1].text in ("function", "var", "let", "const")
                  for i, t in enumerate(toks))
    for i, t in enumerate(toks):
        if t.kind != "id" or cx.is_member(i):
            continue
        low = t.text.lower()
        nxt = cx.at(i + 1)
        if low == "for" and nxt is not None and nxt.kind == "id" and nxt.text.lower() == "each" \
                and nxt.line == t.line and cx.txt(i + 2) not in ("(", ":", "=", ","):
            emit(t, "'For Each' is UCS:M syntax. A JavaScript UCS has no For Each in code: the object "
                    "type is set in the UCS Manager dialog and the script sees it as _this.")
        elif low == "end" and nxt is not None and nxt.kind == "id" and nxt.text.lower() == "if" \
                and nxt.line == t.line:
            emit(t, "'End If' is UCS:M syntax. In JavaScript close the block with '}'.")
        elif low == "then" and cx.txt(i + 1) not in ("(", ":", "=", ".") and i > 0 \
                and any(p.line == t.line and p.kind == "id" and p.text.lower() in ("if", "elseif")
                        for p in toks[max(0, i - 40):i]):
            emit(t, "'Then' is UCS:M syntax. In JavaScript write if (cond) { ... }.")
        elif t.text == "Imp" and cx.txt(i + 1) == "(" and not own_imp:
            emit(t, "Imp() is the UCS:M name. In JavaScript convert millimetres with Imperial(mm).")
        elif low == "dim":
            j = i + 1
            while j < n and toks[j].line == t.line:
                if toks[j].kind == "id" and toks[j].text.lower() == "as":
                    emit(t, "'Dim ... As' is UCS:M syntax. In JavaScript declare with var/let/const "
                            "and create CAD or shape objects with _cvSystem.CreateObject(\"cvLine\").")
                    break
                j += 1
        # Name<meas> = value
        if cx.txt(i + 1) == "<" and nxt is not None and t.end == nxt.pos and \
                cx.at(i + 2) is not None and toks[i + 2].kind == "id" and \
                toks[i + 2].text.lower() in vtypes and toks[i + 1].end == toks[i + 2].pos and \
                cx.txt(i + 3) in (">", ">=") and toks[i + 2].end == toks[i + 3].pos:
            tail = cx.at(i + 4)
            if cx.txt(i + 3) == ">=" or (tail is not None and tail.text == "="):
                emit(t, "'%s<%s> = ...' is a UCS:M typed assignment. In JavaScript use "
                        "_this.SetParameter('%s', value, VAL_...) or a plain var."
                     % (t.text, toks[i + 2].text, t.text))
    if count > cap:
        last = toks[-1]
        F("error", "js-ucs-m-syntax", (toks[0].line, toks[0].col),
          "... %d more UCS:M constructs not listed. This looks like a UCS:M script, not JavaScript."
          % (count - cap))


def _check_member(obj, name_tok, members, F, prefix, is_call, extra_hint=""):
    name = name_tok.text
    if name in members or name in COMMON_MEMBERS:
        return
    ci = {}
    for m in members:
        ci.setdefault(m.lower(), m)
    if name.lower() in ci:
        right = ci[name.lower()]
        F("warning", "js-wrong-case", name_tok,
          "%s.%s: member names are case-sensitive in JavaScript; the correct form is %s.%s%s."
          % (prefix, name, prefix, right, "(...)" if is_call else ""), [right])
        return
    sugg = nearest(name, members, 3)
    if is_call:
        msg = "%s.%s(...) is not a method of %s." % (prefix, name, obj)
    else:
        msg = "%s.%s is not a property of %s." % (prefix, name, obj)
    msg += extra_hint
    F("warning", "js-unknown-member", name_tok, msg, sugg)


def _rule_members(cx, declared, sets, F):
    if not sets:
        return
    toks = cx.toks
    for i, t in enumerate(toks):
        if t.kind != "id" or t.text not in OBJ_KINDS or cx.is_member(i) or t.text in declared:
            continue
        if cx.txt(i + 1) not in (".", "?.") or cx.at(i + 2) is None or toks[i + 2].kind != "id":
            continue
        kind = OBJ_KINDS[t.text]
        members = sets.get(kind)
        if not members:
            continue
        is_call = cx.txt(i + 3) == "("
        label = "Assembly (%s)" % t.text if kind == "Assembly" else t.text
        hint = ""
        if kind == "Assembly":
            hint = (" Parameters are not exposed as properties: read with "
                    "GetParameterValue('NAME'), write with SetParameter('NAME', value, VAL_...).")
        _check_member(label, toks[i + 2], members, F, t.text, is_call, hint)


def _rule_shape_members(cx, sets, F):
    members = sets.get("Shape")
    if not members or not sets.get("_cvSystem") or sets.get("_cvSystem") is sets.get("Assembly"):
        return
    toks = cx.toks
    kinds: Dict[str, Set[str]] = {}
    for i, t in enumerate(toks):
        if t.text != "=" or i == 0 or toks[i - 1].kind != "id" or cx.is_member(i - 1):
            continue
        var = toks[i - 1].text
        k = "other"
        a, b, c, d = (cx.txt(i + 1), cx.txt(i + 2), cx.txt(i + 3), cx.txt(i + 4))
        if a == "_cvSystem" and b == "." and c == "CreateObject" and d == "(":
            ar = cx.args(i + 4)
            if ar and len(ar) == 1 and len(ar[0]) == 1 and ar[0][0].kind == "str" \
                    and ar[0][0].text[1:-1] == "cvShape":
                k = "shape"
        elif cx.at(i + 1) is not None and toks[i + 1].kind == "id" and b == "." and c == "GetShape" \
                and d == "(" and (i + 4) in cx.match and cx.txt(cx.match[i + 4] + 1) != ".":
            k = "shape"
        kinds.setdefault(var, set()).add(k)
    shape_vars = {v for v, ks in kinds.items() if ks == {"shape"}}
    if not shape_vars:
        return
    for i, t in enumerate(toks):
        if t.kind == "id" and t.text in shape_vars and not cx.is_member(i) \
                and cx.txt(i + 1) == "." and cx.at(i + 2) is not None and toks[i + 2].kind == "id":
            name_tok = toks[i + 2]
            name = name_tok.text
            if name in members or name in COMMON_MEMBERS:
                continue
            ci = {m.lower(): m for m in members}
            if name.lower() in ci:
                F("warning", "js-unknown-shape-member", name_tok,
                  "%s.%s: Shape member names are case-sensitive; the correct form is %s."
                  % (t.text, name, ci[name.lower()]), [ci[name.lower()]])
            else:
                sugg = nearest(name, members, 3)
                F("warning", "js-unknown-shape-member", name_tok,
                  "%s.%s is not a member of the Shape object. %s" % (t.text, name, SHAPE_HELP), sugg)


def _rule_constants(cx, declared, known, F):
    consts = set(getattr(known, "js_constants", None) or ())
    if not consts:
        return
    toks = cx.toks
    for i, t in enumerate(toks):
        if t.kind != "id" or not CONST_PREFIX.match(t.text):
            continue
        if t.text in consts or t.text in declared or cx.is_member(i):
            continue
        if cx.txt(i + 1) == ":" and cx.txt(i - 1) in ("{", ","):
            continue            # object literal key
        sugg = nearest(t.text, consts, 3)
        F("warning", "js-unknown-constant", t,
          "%s is not a Cabinet Vision constant and is not declared in this script (constants are "
          "case-sensitive; if it is a public variable set in the UCS Manager, ignore this)."
          % t.text, sugg)


def _rule_addcad(cx, F):
    toks = cx.toks
    first_remove = None
    for i, t in enumerate(toks):
        if t.kind == "id" and t.text == "RemoveCAD" and cx.is_member(i) and cx.txt(i + 1) == "(":
            first_remove = t.pos
            break
    for i, t in enumerate(toks):
        if t.kind == "id" and t.text == "AddCAD" and cx.is_member(i) and cx.txt(i + 1) == "(":
            if first_remove is None or first_remove > t.pos:
                F("hint", "js-addcad-no-removecad", t,
                  "AddCAD() with no RemoveCAD() earlier in the script: CAD objects accumulate on every "
                  "rebuild (CVJ and memory bloat). Did you mean to call _this.RemoveCAD(AXIS_XY) first?")
            return


def _rule_mm_literal(cx, F):
    toks = cx.toks
    for i, t in enumerate(toks):
        # obj.DX = 600;
        if t.kind == "id" and t.text in POS_PROPS and cx.is_member(i) and cx.txt(i + 1) == "=":
            j = i + 2
            if cx.txt(j) in ("-", "+"):
                j += 1
            v = cx.at(j)
            if v is not None and v.kind == "num" and cx.stmt_end(j + 1):
                val = _num_value(v)
                if val is not None and abs(val) > 20:
                    F("hint", "js-mm-literal", v,
                      "Is %s millimetres? The API works in inches; if so write .%s = Imperial(%s)."
                      % (v.text, t.text, v.text))
        # obj.SetParameter("NAME", 600, VAL_MEASUREMENT)
        elif t.kind == "id" and t.text == "SetParameter" and cx.is_member(i) and cx.txt(i + 1) == "(":
            ar = cx.args(i + 1)
            if ar and len(ar) >= 3 and len(ar[2]) == 1 and ar[2][0].text == "VAL_MEASUREMENT":
                a = [x for x in ar[1] if x.text not in ("-", "+")]
                if len(a) == 1 and a[0].kind == "num" and len(ar[1]) <= 2:
                    val = _num_value(a[0])
                    if val is not None and abs(val) > 20:
                        F("hint", "js-mm-literal", a[0],
                          "Is %s millimetres? A VAL_MEASUREMENT parameter is stored in inches; if so "
                          "pass Imperial(%s)." % (a[0].text, a[0].text))


def _rule_net_list(cx, F):
    toks, n = cx.toks, cx.n
    form = ("GetChildren()/GetDescendants() return a .NET List, not a JS array: use .Count for the size "
            "and .Item(i) to read element i (e.g. for (var i = 0; i < list.Count; i++) { var c = list.Item(i); }).")

    def flag_after(k, label):
        """k = index right after the closing ')' of a Get* call (or a list variable)."""
        a, b = cx.txt(k), cx.txt(k + 1)
        if a in (".", "?.") and b in ARRAY_MEMBERS:
            F("hint", "js-net-list", toks[k + 1],
              "Did you expect a JS array? %s.%s does not exist on a .NET List (it is undefined, so a loop "
              "silently runs zero times). %s" % (label, b, form))
        elif a == "[":
            F("hint", "js-net-list", toks[k],
              "%s[i] on a .NET List: the documented element accessor is .Item(i) (one probe saw [i] work, "
              "but it depends on the interop layer). %s" % (label, form))

    def list_call_end(i):
        """If toks[i] is a Get* method call, return the index after its ')'."""
        t = toks[i]
        if t.kind == "id" and t.text in GRAB and cx.is_member(i) and cx.txt(i + 1) == "(" \
                and (i + 1) in cx.match:
            return cx.match[i + 1] + 1
        return None

    listvars: Dict[str, Set[str]] = {}
    for i, t in enumerate(toks):
        end = list_call_end(i)
        if end is not None:
            flag_after(end, t.text + "()")
            # for (x of a.GetChildren())
            # find the start of the receiver chain: walk back over id . id . ...
            s = i - 1
            while s - 1 >= 0 and toks[s].text in (".", "?.") and toks[s - 1].kind == "id":
                s -= 2
            if cx.txt(s) == "of" and cx.txt(end) == ")":
                F("hint", "js-net-list", toks[s],
                  "for...of over a .NET List returned by %s(): iteration support depends on the "
                  "interop layer. %s" % (t.text, form))
        # var = ... .GetChildren(...)   (list assigned to a variable)
        if t.text == "=" and i > 0 and toks[i - 1].kind == "id" and not cx.is_member(i - 1):
            var = toks[i - 1].text
            j = i + 1
            k = "other"
            # skip receiver chain id . id . Get*(
            while j + 1 < n and toks[j].kind == "id" and cx.txt(j + 1) in (".", "?."):
                end2 = list_call_end(j + 2)
                if end2 is not None:
                    if cx.stmt_end(end2):
                        k = "list"
                    break
                j += 2
            listvars.setdefault(var, set()).add(k)
    lv = {v for v, ks in listvars.items() if ks == {"list"}}
    if not lv:
        return
    for i, t in enumerate(toks):
        if t.kind == "id" and t.text in lv and not cx.is_member(i):
            flag_after(i + 1, t.text)
            if cx.txt(i - 1) == "of" and cx.txt(i + 1) == ")":
                F("hint", "js-net-list", t,
                  "for...of over %s, a .NET List from GetChildren()/GetDescendants(): iteration support "
                  "depends on the interop layer. %s" % (t.text, form))


_OP_HEADER = re.compile(
    r"(?:for\s*each|applies\s+to|apply\s+to|runs\s+on|target)[^\n]*\boperation\b|operation[- ]context|"
    r"\boperation\s+(?:script|ucs)\b", re.I)


def _rule_hardware(cx, text, comments, F):
    toks = cx.toks
    first = toks[0].pos if toks else len(text)
    header = "\n".join(c for p, c in comments if p < first)
    if not _OP_HEADER.search(header):
        return
    for i, t in enumerate(toks):
        if t.kind == "id" and t.text == "CreateChild" and cx.is_member(i) and cx.txt(i - 2) == "_this" \
                and cx.txt(i + 1) == "(" and cx.txt(i + 2) == "OBJ_HARDWARE":
            F("hint", "js-hardware-on-operation", t,
              "The header says this script applies to an operation: can Hardware be attached there? "
              "In an Operation-context script _this.CreateChild(OBJ_HARDWARE, ...) is reported not to work; "
              "run the script on the owning Part (or use _this.GetParent().CreateChild(...)).")
