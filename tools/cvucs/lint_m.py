"""Linter for the classic Cabinet Vision UCS macro language ("UCS:M").

Design: ``_scan`` splits the script into lines whose ``code`` text has comments
removed and string contents blanked (columns preserved), so no rule ever fires
inside a comment or a string.  Independent ``_rule_*`` functions then look at
the scanned lines.  Every rule is case-insensitive.

Severity policy: ``error`` only for what the language never allows (checked
against the help and 427 working corpus scripts); unknown names are
``warning``; undecidable style points are ``hint``.

Rules: m-endif, m-unknown-tag, m-unbalanced, m-foreign-comment, m-foreign-syntax,
m-string, m-unknown-class, m-unknown-part, m-unknown-param, m-no-foreach,
m-attr-no-guard, m-meas-no-unit, m-parent-on-cabinet.
"""
from __future__ import annotations

import difflib
import re
from typing import Dict, List, Optional, Set

from .lint_common import Finding
from .search import nearest

# Value-type tags: fallback when known.value_types is empty.
BUILTIN_TAGS = {"style", "meas", "int", "desc", "bool", "deg", "val", "text",
                "dec", "crncy", "lst", "type"}


# Internal names that working scripts use constantly but the help's part list lacks
# (For Each DOR: 88 corpus scripts, DWR: 51, DOR_OPEN: 25, TRAY_OPEN: 9, DWR_OPEN: 7).
EXTRA_PART_NAMES = {"DOR", "DWR", "DOR_OPEN", "DWR_OPEN", "TRAY_OPEN"}

# Classes whose names are operation/connector names not in the part list (For Each LFVBORE | LRVBORE Linebore,
# For Each _DGFRVBORE | LBOREMASTER Operation): the part-name check does not apply to them.
SHOP_NAMED_CLASSES = {"operation", "linebore", "mlinebore", "hole", "mhole", "dado", "dadoex", "mdado",
                      "mdadoex", "route", "hardware", "line", "arc", "connection", "ijoint", "dovetail",
                      "blinddado", "mblinddado", "ngacsry", "acamdwg"}


class _Line(object):
    __slots__ = ("no", "raw", "code", "stripped", "low")

    def __init__(self, no, raw, code):
        self.no = no
        self.raw = raw
        self.code = code                      # comments removed, string contents blanked
        self.stripped = code.strip()
        self.low = self.stripped.lower()


def _f(sev, rule, line, col, msg, sugg=None):
    return Finding(sev, rule, line, col, msg, list(sugg or []))


# ---------------------------------------------------------------- scanner

_RE_FOREIGN_START = (
    (re.compile(r"^\s*#"), "#"),
    (re.compile(r"^\s*//"), "//"),
    (re.compile(r"^\s*/\*"), "/*"),
    (re.compile(r"^\s*rem(?:\s+(?![=:<+\-*/])\S|\s*$)", re.I), "REM"),
)


def _scan(text: str, findings: List[Finding]) -> List[_Line]:
    """Split into _Line objects; report comment/string-level problems."""
    out: List[_Line] = []
    in_str: Optional[tuple] = None        # (line, col) where a multi-line <lst> string began
    in_block = False                      # inside /* ... */
    for no, raw in enumerate(text.split("\n"), 1):
        raw = raw.rstrip("\r")
        chars: List[str] = []
        i, n = 0, len(raw)

        if in_block:
            end = raw.find("*/")
            if end < 0:
                out.append(_Line(no, raw, " " * n))
                continue
            in_block = False
            chars.append(" " * (end + 2))
            i = end + 2
        elif in_str is None:
            for rx, label in _RE_FOREIGN_START:
                if rx.match(raw):
                    findings.append(_f(
                        "error", "m-foreign-comment", no, len(raw) - len(raw.lstrip()) + 1,
                        "'%s' is not a UCS:M comment; the only comment character is ';' "
                        "(for example '; my note')." % label, ["; my note"]))
                    if label == "/*" and "*/" not in raw:
                        in_block = True
                    break
            else:
                label = None
            if label is not None:
                out.append(_Line(no, raw, " " * n))
                continue
            if raw.lstrip().startswith("'"):
                # A line that begins with ' and whose quotes do not pair up is a BASIC remark.
                first = raw.index("'")
                if raw.find("'", first + 1) < 0 and not raw.lstrip().lower().startswith("'<lst>"):
                    findings.append(_f(
                        "error", "m-foreign-comment", no, len(raw) - len(raw.lstrip()) + 1,
                        "A line starting with ' is not a comment in UCS:M (' delimits strings); "
                        "start remarks with ';'.", ["; remark"]))
                    out.append(_Line(no, raw, " " * n))
                    continue

        while i < n:
            ch = raw[i]
            if in_str is not None:
                end = raw.find("'", i)
                if end < 0:
                    chars.append(" " * (n - i))
                    i = n
                else:
                    chars.append(" " * (end - i) + "'")
                    i = end + 1
                    in_str = None
                continue
            if ch == ";":
                chars.append(" " * (n - i))
                i = n
            elif ch == "'":
                end = raw.find("'", i + 1)
                if end >= 0:
                    chars.append("'" + " " * (end - i - 1) + "'")
                    i = end + 1
                elif raw[i + 1:i + 6].lower() == "<lst>":
                    # Help shows a <lst> value continued on the next line; the corpus never does.
                    in_str = (no, i + 1)
                    chars.append("'" + " " * (n - i - 1))
                    i = n
                else:
                    findings.append(_f(
                        "error", "m-string", no, i + 1,
                        "Unterminated string: a ' was opened but never closed on this line. "
                        "Strings are written 'like this'.", []))
                    chars.append(" " * (n - i))
                    i = n
            elif ch == "/" and raw[i + 1:i + 2] == "*":
                end = raw.find("*/", i + 2)
                findings.append(_f(
                    "error", "m-foreign-comment", no, i + 1,
                    "'/* */' is not a UCS:M comment; use ';' at the start of each remark.", ["; remark"]))
                if end < 0:
                    in_block = True
                    chars.append(" " * (n - i))
                    i = n
                else:
                    chars.append(" " * (end + 2 - i))
                    i = end + 2
            else:
                chars.append(ch)
                i += 1
        out.append(_Line(no, raw, "".join(chars)))
    if in_str is not None:
        findings.append(_f(
            "error", "m-string", in_str[0], in_str[1],
            "Unterminated multi-line <lst> string: the closing ' is missing.", []))
    return out


# ---------------------------------------------------------------- rules

_RE_ENDIF = re.compile(r"\b(endif|elseif|end-if|end_if)\b", re.I)


def _rule_endif(lines, findings):
    for ln in lines:
        m = _RE_ENDIF.search(ln.code)
        if m:
            w = m.group(1).lower()
            fix = "else" if w == "elseif" else "end if"
            msg = "'%s' does not exist in UCS:M; write %s." % (
                m.group(1), "'Else' followed by a nested 'If … Then … End If'" if w == "elseif"
                else "'End If' as two words")
            findings.append(_f("error", "m-endif", ln.no, m.start() + 1, msg, [fix]))


_RE_TAG = re.compile(r"(?<=[A-Za-z0-9_}\]\u0590-\u05FF])<([A-Za-z]+)>")


def _rule_unknown_tag(lines, known, findings):
    tags = set(known.value_types) if known.value_types else set(BUILTIN_TAGS)
    for ln in lines:
        for m in _RE_TAG.finditer(ln.code):
            tag = m.group(1).lower()
            if tag not in tags:
                findings.append(_f(
                    "error", "m-unknown-tag", ln.no, m.start() + 1,
                    "Unknown value type <%s>; valid tags are %s (for example X<meas> = 10)." % (
                        m.group(1), ", ".join("<%s>" % t for t in sorted(tags))),
                    nearest(tag, tags)))


_RE_IF = re.compile(r"^if\b", re.I)
_RE_WHILE = re.compile(r"^while\b", re.I)
_RE_THEN = re.compile(r"\bthen\b", re.I)
_RE_THEN_END = re.compile(r"\bthen\s*$", re.I)
_RE_DO = re.compile(r"\bdo\s*$", re.I)
_RE_ELSE = re.compile(r"^else\b", re.I)
# 'EndIf' / 'End-If' are reported by m-endif; for balance purposes they still close the block,
# and 'ElseIf' counts as an Else, so one typo does not cascade into unbalanced errors.
_RE_ENDIF2 = re.compile(r"^(end\s+if|endif|end-if|end_if)\b", re.I)
_RE_ELSEIF = re.compile(r"^elseif\b", re.I)
_RE_ENDWHILE = re.compile(r"^end\s+while\b", re.I)


def _rule_blocks(lines, findings):
    """if/then/else/end if and while/do/end while balance; if-without-Then."""
    stack: List[list] = []        # [kind, line_no, saw_else]
    last = 1
    for ln in lines:
        s = ln.stripped
        if not s:
            continue
        last = ln.no
        col = len(ln.code) - len(ln.code.lstrip()) + 1
        if _RE_IF.match(s):
            if not _RE_THEN.search(s):
                findings.append(_f(
                    "error", "m-foreign-syntax", ln.no, col,
                    "'If' without 'Then': UCS:M writes 'If <condition> Then' with Then ending the line.",
                    ["If <condition> Then"]))
                stack.append(["if", ln.no, False])
            elif _RE_THEN_END.search(s):
                stack.append(["if", ln.no, False])
            # 'If c Then stmt' on one line: never seen in the corpus or the help; treated
            # as a self-contained statement (no end if expected).
        elif _RE_WHILE.match(s):
            if not _RE_DO.search(s):
                findings.append(_f(
                    "error", "m-foreign-syntax", ln.no, col,
                    "'While' without 'Do': UCS:M writes 'While <condition> Do' … 'End While'.",
                    ["While <condition> Do"]))
            stack.append(["while", ln.no, False])
        elif _RE_ELSEIF.match(s):
            if not stack or stack[-1][0] != "if":
                findings.append(_f("error", "m-unbalanced", ln.no, col,
                                   "'ElseIf' without a matching open 'If … Then'.", []))
        elif _RE_ELSE.match(s):
            if not stack or stack[-1][0] != "if":
                findings.append(_f(
                    "error", "m-unbalanced", ln.no, col,
                    "'Else' without a matching open 'If … Then'.", []))
            elif stack[-1][2]:
                findings.append(_f(
                    "error", "m-unbalanced", ln.no, col,
                    "Second 'Else' in the same If block (opened at line %d)." % stack[-1][1], []))
            else:
                stack[-1][2] = True
        elif _RE_ENDIF2.match(s):
            if not stack:
                findings.append(_f("error", "m-unbalanced", ln.no, col,
                                   "'End If' without a matching 'If … Then'.", []))
            elif stack[-1][0] == "while":
                findings.append(_f(
                    "error", "m-unbalanced", ln.no, col,
                    "'End If' found while the 'While' from line %d is still open; "
                    "close it with 'End While' first." % stack[-1][1], ["End While"]))
            else:
                stack.pop()
        elif _RE_ENDWHILE.match(s):
            if not stack:
                findings.append(_f("error", "m-unbalanced", ln.no, col,
                                   "'End While' without a matching 'While … Do'.", []))
            elif stack[-1][0] == "if":
                findings.append(_f(
                    "error", "m-unbalanced", ln.no, col,
                    "'End While' found while the 'If' from line %d is still open; "
                    "close it with 'End If' first." % stack[-1][1], ["End If"]))
            else:
                stack.pop()
    for kind, no, _e in stack:
        findings.append(_f(
            "error", "m-unbalanced", no, 1,
            "'%s' opened here is never closed (missing '%s')." % (
                "If" if kind == "if" else "While", "End If" if kind == "if" else "End While"),
            ["End If" if kind == "if" else "End While"]))
    if stack:
        n_if = sum(1 for k in stack if k[0] == "if")
        n_wh = len(stack) - n_if
        parts = []
        if n_if:
            parts.append("%d `End If`" % n_if)
        if n_wh:
            parts.append("%d `End While`" % n_wh)
        findings.append(_f("error", "m-unbalanced", last, 1,
                           "Script ends with unclosed blocks: missing " + " and ".join(parts) + ".", []))


_RE_DIM = re.compile(r"^dim\b", re.I)
_RE_DIM_NEW = re.compile(r"^dim\s+(\S+)\s+as\s+new\s+(\w+)\s*$", re.I)
_RE_DIM_AS = re.compile(r"^dim\s+\S+\s+as\s+(?!new\b)(\w+)", re.I)
_RE_SUBFN = re.compile(r"^(sub|function)\s+\w", re.I)
_RE_ENDSUB = re.compile(r"^end\s+(sub|function|select|with|try|class|module|for|namespace)\b", re.I)
_RE_DEF = re.compile(r"^(def\s+\w+|elif\b|class\s+\w+|try\b|except\b|finally\b)")
_RE_COLON_BLOCK = re.compile(r"^(if|else|for|while|with|def|elif|try|except|finally|class)\b.*:$", re.I)
_RE_FUNCEXPR = re.compile(r"\bfunction\s*\w*\s*\(", re.I)
_RE_VAR = re.compile(r"^(var|let|const)\s+[A-Za-z_$]", re.I)
_RE_IIF = re.compile(r"\bIIF\s*\(", re.I)
_RE_DOLLAR = re.compile(r"[A-Za-z_]\w*\$")
_RE_BASIC_STMT = re.compile(r"^(wend|next(\s+\w+)?|select\s+case\b.*|goto\s+\w+|gosub\s+\w+|msgbox\b.*|loop(\s+(while|until)\b.*)?)$", re.I)
_RE_NEQ_BASIC = re.compile(r"<>")
_RE_LOGIC_C = re.compile(r"&&|\|\|")


def _rule_foreign_syntax(lines, findings):
    for ln in lines:
        s, low, code = ln.stripped, ln.low, ln.code
        if not s:
            continue
        col = len(code) - len(code.lstrip()) + 1

        if _RE_DIM.match(s):
            m = _RE_DIM_AS.match(s)
            if m:
                findings.append(_f(
                    "error", "m-foreign-syntax", ln.no, col,
                    "'Dim x As %s' is BASIC; UCS:M creates objects with 'Dim Name As New Class' "
                    "(for example 'Dim BOARD As New Part')." % m.group(1), ["Dim BOARD As New Part"]))
            elif not _RE_DIM_NEW.match(s):
                findings.append(_f(
                    "error", "m-foreign-syntax", ln.no, col,
                    "Malformed Dim: UCS:M only has 'Dim Name As New Class' (for example 'Dim BOARD As New Part').",
                    ["Dim BOARD As New Part"]))
        if _RE_SUBFN.match(s) or _RE_ENDSUB.match(s):
            findings.append(_f(
                "error", "m-foreign-syntax", ln.no, col,
                "Sub/Function blocks do not exist in UCS:M; a script is a flat list of "
                "'For Each … <Class>' sections with If/While blocks.", []))
        elif _RE_DEF.match(low) or _RE_COLON_BLOCK.match(s):
            findings.append(_f(
                "error", "m-foreign-syntax", ln.no, col,
                "Python-style block (def/elif/':'-terminated line) is not UCS:M; use "
                "'If <cond> Then' … 'Else' … 'End If'.", []))
        elif _RE_VAR.match(s):
            findings.append(_f(
                "error", "m-foreign-syntax", ln.no, col,
                "'var/let/const' is JavaScript; in UCS:M declare typed values as 'Name<type> = value' "
                "(for example 'X<meas> = 10').", []))
        elif _RE_BASIC_STMT.match(s):
            findings.append(_f(
                "error", "m-foreign-syntax", ln.no, col,
                "BASIC statement '%s' does not exist in UCS:M; loops are 'While <cond> Do' … 'End While'." % s.split()[0], []))
        if s.endswith("{") or re.match(r"^\}\s*(else\b.*)?$", s, re.I):
            findings.append(_f(
                "error", "m-foreign-syntax", ln.no, col,
                "Brace blocks '{ }' are JavaScript; UCS:M blocks end with 'End If' / 'End While' "
                "(braces only mean {name} substitution).", []))
        m = _RE_FUNCEXPR.search(code)
        if m:
            findings.append(_f(
                "error", "m-foreign-syntax", ln.no, m.start() + 1,
                "'function (' is JavaScript; this script is detected as UCS:M, which has no user functions.", []))
        m = _RE_IIF.search(code)
        if m:
            findings.append(_f(
                "error", "m-foreign-syntax", ln.no, m.start() + 1,
                "IIF() does not exist in UCS:M; use 'If <cond> Then X = a Else X = b End If' on separate lines.", []))
        m = _RE_DOLLAR.search(code)
        if m:
            findings.append(_f(
                "error", "m-foreign-syntax", ln.no, m.start() + 1,
                "'$' type suffix is BASIC; give text a tag instead: Name<text> = 'value'.", []))
        m = _RE_NEQ_BASIC.search(code)
        if m:
            findings.append(_f(
                "error", "m-foreign-syntax", ln.no, m.start() + 1,
                "'<>' is BASIC; the UCS:M inequality operator is '!='.", ["!="]))
        m = _RE_LOGIC_C.search(code)
        if m:
            findings.append(_f(
                "error", "m-foreign-syntax", ln.no, m.start() + 1,
                "'%s' is not a UCS:M operator; use '&' / 'and' for AND, '|' / 'or' for OR, '==' for equality." % m.group(0),
                ["&", "|"]))
        m = re.search(r"(?<![\w.])Imperial\s*\(", code, re.I)
        if m:
            findings.append(_f(
                "error", "m-foreign-syntax", ln.no, m.start() + 1,
                "Imperial() is the JavaScript name; in UCS:M write a unit suffix (3mm) or Imp(3).", ["Imp("]))
        i = code.find('"')
        if i >= 0:
            findings.append(_f(
                "error", "m-foreign-syntax", ln.no, i + 1,
                "Double quotes are not used in UCS:M; strings are written with single quotes: 'text'.", ["'text'"]))


_RE_FOREACH = re.compile(r"^for\s+each\b(.*)$", re.I)


def _foreach_parts(s):
    """('names', 'class') from the text after 'For Each'; class None when missing."""
    rest = s.strip()
    m = re.match(r"^(.*\S)\s+(\w+)$", rest)
    if not m:
        return rest, None
    return m.group(1), m.group(2)


def _rule_classes_and_parts(lines, known, findings):
    fe_classes = known.for_each_classes
    dim_classes = known.dim_classes
    parts_pool = set(known.parts) | set(known.tree_nodes)
    if parts_pool:                      # empty vocabulary -> skip the check entirely
        parts_pool |= EXTRA_PART_NAMES
    for ln in lines:
        s = ln.stripped
        if not s:
            continue
        col = len(ln.code) - len(ln.code.lstrip()) + 1
        m = _RE_FOREACH.match(s)
        if m:
            names, cls = _foreach_parts(m.group(1))
            if cls is None or not names:
                if fe_classes or parts_pool:
                    findings.append(_f(
                        "warning", "m-unknown-class", ln.no, col,
                        "'For Each' needs a name list and a class: 'For Each <names> <Class>' "
                        "(for example 'For Each CAB Assembly').", ["For Each CAB Assembly"]))
                continue
            if fe_classes and cls.lower() not in fe_classes:
                ccol = ln.code.rfind(cls) + 1
                if cls.lower() in ("cabinet", "cabinets", "cab") and "assembly" in fe_classes:
                    near = ["Assembly"]       # a cabinet is targeted as 'For Each CAB Assembly'
                else:
                    near = nearest(cls, fe_classes, 5)
                findings.append(_f(
                    "warning", "m-unknown-class", ln.no, ccol,
                    "Unknown For Each class '%s'; valid classes include %s." % (
                        cls, ", ".join(near or sorted(fe_classes)[:5])),
                    near))
            if parts_pool and cls.lower() not in SHOP_NAMED_CLASSES:
                for name in names.split("|"):
                    name = name.strip()
                    base = re.sub(r"@.*$", "", name).strip()
                    if not base or base == "*" or "{" in base or "." in base or base.startswith("_"):
                        continue
                    if base.lower() == "cab" or base.upper() in parts_pool:
                        continue
                    ncol = ln.code.lower().find(base.lower()) + 1
                    findings.append(_f(
                        "warning", "m-unknown-part", ln.no, ncol,
                        "Unknown part name '%s' in For Each list; known part codes include %s." % (
                            base, ", ".join(nearest(base, parts_pool) or ["(none close)"])),
                        nearest(base, parts_pool)))
            continue
        if dim_classes and _RE_DIM.match(s):
            md = _RE_DIM_NEW.match(s)
            if md and md.group(2).lower() not in dim_classes:
                cls = md.group(2)
                findings.append(_f(
                    "warning", "m-unknown-class", ln.no, ln.code.rfind(cls) + 1,
                    "Unknown Dim class '%s'; valid classes include %s." % (
                        cls, ", ".join(nearest(cls, dim_classes, 5) or sorted(dim_classes)[:5])),
                    nearest(cls, dim_classes)))


_RE_ASSIGN_OP = re.compile(r"(?<![=!<>:+\-*/])(:=|[-+*/]?=)(?!=)")
_RE_SYSNAME = re.compile(r"(?<![A-Za-z0-9_])(_[A-Za-z0-9_:]*)")
_RE_PUBLIC = re.compile(r"^public\s+", re.I)


def _rule_unknown_param(lines, known, findings):
    if not known.params:
        return
    assigned: Set[str] = set()
    reads: List[tuple] = []
    for ln in lines:
        s = ln.stripped
        if not s:
            continue
        base = len(ln.code) - len(ln.code.lstrip())
        if _RE_FOREACH.match(s):
            continue
        body = _RE_PUBLIC.sub("", s)
        off = base + (len(s) - len(body))
        lhs_end = 0
        if not (_RE_IF.match(body) or _RE_WHILE.match(body)):
            m = _RE_ASSIGN_OP.search(body)
            if m:
                lhs_end = m.start()
                for lm in _RE_SYSNAME.finditer(body[:lhs_end]):
                    assigned.add(lm.group(1).upper())
        if _RE_DIM.match(body):
            for lm in _RE_SYSNAME.finditer(body):
                assigned.add(lm.group(1).upper())
        for rm in _RE_SYSNAME.finditer(body, lhs_end):
            if body[rm.end():rm.end() + 1] == "{":      # _EDG{_Side}X: a partial, built name
                continue
            reads.append((rm.group(1), ln.no, off + rm.start() + 1))
        # {name} substitutions on the left side are reads too
        for rm in _RE_SYSNAME.finditer(body[:lhs_end]):
            if rm.start() > 0 and body[rm.start() - 1] == "{":
                reads.append((rm.group(1), ln.no, off + rm.start() + 1))
    seen: Set[str] = set()
    for name, no, col in reads:
        up = name.upper()
        # Only all-caps system-style names (lower/mixed-case underscore names are shop-defined).
        if not re.match(r"^_[A-Z0-9_]+$", name):
            continue
        if up in assigned or up in known.params or up in seen:
            continue
        seen.add(up)
        # Narrowed on the corpus: 11% of working scripts read all-caps shop attributes
        # (their own all-caps attributes) that are set elsewhere, so a name is only reported
        # when it is a near-miss (>= 0.8 similarity) of a real system parameter, i.e. a likely typo.
        close = difflib.get_close_matches(up, list(known.params), n=3, cutoff=0.8)
        if not close:
            continue
        findings.append(_f(
            "warning", "m-unknown-param", no, col,
            "'%s' is read but never assigned in this script and is not a known system parameter; "
            "did you mean %s?" % (name, ", ".join(close)), close))


def _rule_no_foreach(lines, findings):
    code_lines = [ln for ln in lines if ln.stripped]
    if len(code_lines) <= 3:
        return
    if any(_RE_FOREACH.match(ln.stripped) for ln in code_lines):
        return
    findings.append(_f(
        "warning", "m-no-foreach", code_lines[0].no, 1,
        "Script has no 'For Each <names> <Class>' header, so it never runs on any object; "
        "start with for example 'For Each CAB Assembly'.", ["For Each CAB Assembly"]))


_RE_ATTR_CREATE = re.compile(r"^([\w.@{}]+?)<(lst|desc|style)>\s*(?::=|=)", re.I)


def _rule_attr_no_guard(lines, findings):
    # Hint only. Measured on the corpus (see report): kept as a hint because it is advisory.
    created: Dict[str, tuple] = {}
    guarded: Set[str] = set()
    for ln in lines:
        s = ln.stripped
        if not s:
            continue
        m = _RE_ATTR_CREATE.match(s)
        if m and m.group(2).lower() in ("lst", "desc", "style"):
            base = m.group(1).split(".")[-1].lower()
            created.setdefault(base, (ln.no, len(ln.code) - len(ln.code.lstrip()) + 1))
    if not created:
        return
    text = "\n".join(ln.low for ln in lines)
    for name, (no, col) in created.items():
        if re.search(r"(?<![\w])(?:[\w.@{}<>]*\.)?%s(?:<\w+>)?\s*[!=]=?\s*null\b" % re.escape(name), text):
            continue
        findings.append(_f(
            "hint", "m-attr-no-guard", no, col,
            "Attribute '%s' is created without an 'If %s == null Then' guard; the script will reset the "
            "user's value each time it runs." % (name, name), ["If %s == null Then" % name]))


_RE_MEAS_BARE = re.compile(r"^([\w.@{}]+?)<meas>\s*(?::=|=)\s*(-?\d+(?:\.\d+)?)\s*$", re.I)


def _rule_meas_no_unit(lines, findings):
    # Bare numbers on <meas> are routine in working scripts (the value follows the active unit
    # system), so this is a hint with a neutral message and 0 is never reported.
    for ln in lines:
        m = _RE_MEAS_BARE.match(ln.stripped)
        if m and float(m.group(2)) != 0:
            findings.append(_f(
                "hint", "m-meas-no-unit", ln.no, ln.code.find(m.group(2)) + 1,
                "'%s<meas> = %s' has no unit, so it is read in the active unit system (inches or mm); "
                "write %smm / %sin to pin it." % (m.group(1), m.group(2), m.group(2), m.group(2)),
                ["%smm" % m.group(2), "%sin" % m.group(2)]))


_RE_PARENT_COLON = re.compile(r"(?<![\w.:)]):(DX|DY|DZ|X|Y|Z)\b", re.I)


def _rule_parent_on_cabinet(lines, findings):
    """In a 'For Each ... Assembly' script a leading ':' in an If / While condition
    reads the cabinet's PARENT (the wall face), not the cabinet."""
    in_assembly = False
    for ln in lines:
        s = ln.stripped
        if not s:
            continue
        m = _RE_FOREACH.match(s)
        if m:
            _names, cls = _foreach_parts(m.group(1))
            in_assembly = bool(cls) and cls.lower() == "assembly"
            continue
        if not in_assembly or not (_RE_IF.match(s) or _RE_WHILE.match(s)):
            continue
        for pm in _RE_PARENT_COLON.finditer(ln.code):
            name = pm.group(1).upper()
            findings.append(_f(
                "hint", "m-parent-on-cabinet", ln.no, pm.start() + 1,
                "':%s' in a cabinet script is the cabinet's parent (the wall), not the cabinet. "
                "For the cabinet's own value write %s or Cab.%s. (Inside 'NewObj.Prop = ...' "
                "a ':' does mean the cabinet.)" % (name, name, name),
                [name, "Cab." + name]))

# ---------------------------------------------------------------- entry

def lint_m(text: str, known) -> List[Finding]:
    """Lint a UCS:M script; returns findings sorted by position."""
    findings: List[Finding] = []
    lines = _scan(text, findings)
    _rule_endif(lines, findings)
    _rule_unknown_tag(lines, known, findings)
    _rule_blocks(lines, findings)
    _rule_foreign_syntax(lines, findings)
    _rule_classes_and_parts(lines, known, findings)
    _rule_unknown_param(lines, known, findings)
    _rule_no_foreach(lines, findings)
    _rule_attr_no_guard(lines, findings)
    _rule_meas_no_unit(lines, findings)
    _rule_parent_on_cabinet(lines, findings)
    findings.sort(key=lambda f: (f.line, f.col, f.rule))
    return findings
