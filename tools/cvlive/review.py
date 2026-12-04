"""Export of the installed scripts and a read-only review of them.

`export_scripts` writes every script of the database to the working folder (one UTF-8 file
per script and an index.json). `review` reads those files only: it works without a database
after an export and never writes to the database. Everything here only reports.
"""
import json
import re
import sys
from pathlib import Path

LANG_BY_MACRO = {0: "ucs-m", 1: "ucs-js"}
LONG_SCRIPT_LINES = 400
SEV_RANK = {"error": 0, "warning": 1, "hint": 2, "note": 3}
GEOMETRY_NAMES = {"X", "Y", "Z", "DX", "DY", "DZ", "QTY"}


# ---------------------------------------------------------------------------- export
def export_scripts(ws, db, include_disabled=False):
    """Write ws.scripts_dir/<id>.ucs (UTF-8, LF) and index.json; remove stale files.

    Returns the index entries. Disabled scripts are skipped unless include_disabled
    (the left-over-copy check of the review needs them).
    """
    ws.ensure()
    out_dir = Path(ws.scripts_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    entries, keep = [], {"index.json"}
    for summary in db.list_scripts():
        if summary.get("disabled") and not include_disabled:
            continue
        row = db.get_script(summary["id"])
        if row is None:
            continue
        code = (row.get("code") or "").replace("\r\n", "\n").replace("\r", "\n")
        fname = "%s.ucs" % row["id"]
        with open(out_dir / fname, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(code)
        keep.add(fname)
        entries.append({
            "id": row["id"], "ordinal": row["ordinal"], "name": row["name"],
            "type": row.get("type", ""),
            "language": LANG_BY_MACRO.get(row.get("macro_type"), "ucs-m"),
            "disabled": bool(row.get("disabled")), "prebuild": bool(row.get("prebuild")),
            "apply_condition": row.get("apply_condition"), "apply_type": row.get("apply_type"),
            "variables": row.get("variables") or [],
            "code_len": len(row.get("code") or ""), "file": fname,
            "created_by_kit": ws.created(row["id"]) is not None,
        })
    for p in out_dir.iterdir():
        if p.is_file() and p.name not in keep and p.suffix in (".ucs", ".json"):
            p.unlink()
    ws.save_json(out_dir / "index.json", entries)
    return entries


# ---------------------------------------------------------------------------- text helpers
def _strip_js_comments(text):
    """Blank out // and /* */ comments, keep strings and the line count."""
    out, i, n, quote = [], 0, len(text), None
    while i < n:
        c = text[i]
        if quote:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 1
            elif c == quote:
                quote = None
        elif c in "'\"`":
            quote = c
            out.append(c)
        elif text.startswith("//", i):
            while i < n and text[i] != "\n":
                i += 1
            continue
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("\n" * text.count("\n", i, j))
            i = j
            continue
        else:
            out.append(c)
        i += 1
    return "".join(out)


def _strip_m_comments(text):
    """Blank out ; comments (a ; inside a single-quoted string is text)."""
    lines = []
    for line in text.split("\n"):
        inq, cut = False, len(line)
        for i, c in enumerate(line):
            if c == "'":
                inq = not inq
            elif c == ";" and not inq:
                cut = i
                break
        lines.append(line[:cut])
    return "\n".join(lines)


def _indent(line):
    s = line.expandtabs(4)
    return len(s) - len(s.lstrip(" "))


# ---------------------------------------------------------------------------- guard heuristic
# "Guarded" means a simple scan can see a condition around a call. The call is guarded when
#  (1) the same line has `if (`, `&&` or `?` before it;
#  (2) a line above it, indented LESS, is an enclosing `if (...)`, `else if` or `} else` opener
#      (walking up the indentation levels, so nested blocks are followed);
#  (3) an earlier line at the same or a lower indent is an early exit: `if (...) return` on one
#      line, or an `if (...) {` whose next line is `return`;
#  (4) the call sits in a function that is called at least once, and every call is guarded.
# It is indentation based on purpose: a script that is not indented gets a false "unguarded"
# note, which says "check by eye". Missing a real unguarded call is the worse mistake.
_RE_IF = re.compile(r"^\s*(\}\s*)?(else\s+)?if\s*\(")
_RE_ELSE = re.compile(r"^\s*\}\s*else\b")
_RE_FUNC = re.compile(r"\bfunction\s+(\w+)\s*\(|\b(?:var|let|const)\s+(\w+)\s*=\s*(?:function\b|\([^)]*\)\s*=>)")
_RE_EARLY = re.compile(r"^\s*if\s*\(.*\)\s*\{?\s*return\b")


def _guarded(lines, idx, pos, depth=0):
    line = lines[idx]
    head = line[:pos]
    if re.search(r"\bif\s*\(|&&|\?", head):
        return True
    cur = _indent(line)
    for j in range(idx - 1, -1, -1):
        prev = lines[j]
        if not prev.strip():
            continue
        ind = _indent(prev)
        if ind < cur:
            if _RE_IF.match(prev) or _RE_ELSE.match(prev):
                return True
            fm = _RE_FUNC.search(prev)
            if fm and depth < 4:
                return _function_only_guarded(lines, fm.group(1) or fm.group(2), j, depth + 1)
            cur = ind
        elif ind <= _indent(line):
            if _RE_EARLY.match(prev):
                return True
            if _RE_IF.match(prev):
                nxt = next((lines[k] for k in range(j + 1, idx) if lines[k].strip()), "")
                if nxt.strip().startswith("return"):
                    return True
    return False


def _function_only_guarded(lines, name, def_idx, depth):
    rx = re.compile(r"\b%s\s*\(" % re.escape(name))
    calls = []
    for k, l in enumerate(lines):
        if k == def_idx:
            continue
        m = rx.search(l)
        if m:
            calls.append((k, m.start()))
    return bool(calls) and all(_guarded(lines, k, p, depth) for k, p in calls)


# ---------------------------------------------------------------------------- per-script scans
_RE_M_ASSIGN = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*(?:<\w+>)?\s*[-+*/]?=(?!=)")
_M_NOT_NAMES = {"if", "while", "dim", "for", "else", "end", "public", "delete", "elseif"}
_RE_M_HEADER = re.compile(r"^\s*for\s+each\s+(.+?)\s+(\w+)\s*$", re.I)
_RE_JS_SETPARAM = re.compile(r"SetParameter\s*\(\s*['\"]([^'\"]+)['\"]")
_RE_JS_PROP_SET = re.compile(r"\.(X|Y|Z|DX|DY|DZ)\s*[-+*/]?=(?!=)")


def _m_assignments(code_lines):
    names = []
    for l in code_lines:
        m = _RE_M_ASSIGN.match(l)
        if m and m.group(1).lower() not in _M_NOT_NAMES:
            names.append(m.group(1))
    return names


def _m_target(code_lines):
    for l in code_lines:
        m = _RE_M_HEADER.match(l)
        if m:
            names = sorted(x.strip().upper() for x in m.group(1).split("|") if x.strip())
            return "%s %s" % ("|".join(names), m.group(2).lower())
    return None


def _js_target(entry):
    cond = (entry.get("apply_condition") or "").strip()
    if not cond:
        return None
    names = sorted(x.strip().upper() for x in cond.split("|") if x.strip())
    return "%s class %s" % ("|".join(names), entry.get("apply_type"))


def _assigned_params(entry, code):
    """(target text, set of parameter names this script assigns) or (None, set())."""
    if entry["language"] == "ucs-js":
        clean = _strip_js_comments(code)
        return _js_target(entry), set(_RE_JS_SETPARAM.findall(clean))
    lines = _strip_m_comments(code).split("\n")
    return _m_target(lines), set(n.upper() for n in _m_assignments(lines))


def _note(code, severity, line, message):
    return {"severity": severity, "line": line, "message": message, "code": code}


def _script_notes(entry, code):
    notes = []
    is_js = entry["language"] == "ucs-js"
    clean = _strip_js_comments(code) if is_js else _strip_m_comments(code)
    lines = clean.split("\n")
    if entry["type"] == "Divider":
        return notes
    if not clean.strip():
        notes.append(_note("empty-script", "warning", None, "The script has no code."))
    nlines = len(code.rstrip("\n").split("\n")) if code.strip() else 0
    if nlines > LONG_SCRIPT_LINES:
        notes.append(_note("long-script", "hint", None,
                           "%d lines: consider splitting it into several scripts." % nlines))
    if is_js:
        if not (entry.get("apply_condition") or "").strip():
            notes.append(_note("js-no-apply-condition", "warning", None,
                               "UCS:JS script with an empty apply condition: it applies to nothing "
                               "or to everything. Set the names it applies to."))
        for i, l in enumerate(lines):
            for m in re.finditer(r"CopyToClipboard\s*\(", l):
                if not _guarded(lines, i, m.start()):
                    notes.append(_note(
                        "clipboard-unguarded", "warning", i + 1,
                        "Clipboard write with no flag or if around it. A script that writes the "
                        "clipboard on every rebuild can crash Cabinet Vision in some screens. "
                        "Check by eye."))
            for m in re.finditer(r"(?<![\w.])alert\s*\(|\.Alert\s*\(", l):
                if not _guarded(lines, i, m.start()):
                    notes.append(_note(
                        "alert-unguarded", "warning", i + 1,
                        "alert/Alert with no if around it: a message box opens on every run of "
                        "every matching object. Check by eye."))
    if entry.get("prebuild"):
        hit = None
        if is_js:
            for i, l in enumerate(lines):
                if re.search(r"CreateChild\s*\(|\.Remove\s*\(|\.RemoveChild\s*\(", l) or \
                        _RE_JS_PROP_SET.search(l):
                    hit = i + 1
                    break
                m = _RE_JS_SETPARAM.search(l)
                if m and m.group(1).upper() in GEOMETRY_NAMES:
                    hit = i + 1
                    break
        else:
            for i, l in enumerate(lines):
                m = _RE_M_ASSIGN.match(l)
                if re.match(r"^\s*delete\b", l, re.I) or re.match(r"^\s*dim\s+\w+\s+as\s+new\b", l, re.I) \
                        or (m and m.group(1).upper() in GEOMETRY_NAMES):
                    hit = i + 1
                    break
        if hit:
            notes.append(_note(
                "prebuild-on-part-change", "warning", hit,
                "Pre-Build is on, but the script adds or deletes parts or changes X Y Z DX DY DZ. "
                "Pre-Build is only for construction parameters."))
    return notes


# ---------------------------------------------------------------------------- linter bridge
def _import_cvucs():
    try:
        from cvucs import known, lint_js, lint_m
    except ImportError:
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from cvucs import known, lint_js, lint_m
    return known, lint_js, lint_m


def _lint(known_obj, lint_js, lint_m, entry, code):
    try:
        text = code.replace("\r\n", "\n")
        found = (lint_js.lint_js if entry["language"] == "ucs-js" else lint_m.lint_m)(text, known_obj)
    except Exception as exc:  # a linter bug must not stop a review
        return [{"severity": "hint", "line": None, "rule": "lint-failed",
                 "message": "The kit's linter failed on this script: %s" % exc}]
    return [{"severity": f.severity, "line": f.line, "rule": f.rule, "message": f.message}
            for f in sorted(found, key=lambda f: (f.line, f.col))]


# ---------------------------------------------------------------------------- system checks
_STEM_TAILS = re.compile(r"\s*(\(kit(?: \d+)?\)|\(copy(?: \d+)?\)|- copy|copy|\(\d+\))\s*$", re.I)


def _stem(name):
    prev, cur = None, (name or "").strip()
    while prev != cur:
        prev, cur = cur, _STEM_TAILS.sub("", cur).strip()
    return cur.casefold()


def _sys(code, severity, message, ids=()):
    return {"severity": severity, "code": code, "line": None, "message": message, "ids": list(ids)}


def _system_checks(entries, codes):
    out = []
    enabled = [e for e in entries if not e["disabled"] and e["type"] != "Divider"]
    seen = {}
    for e in enabled:
        seen.setdefault((e["name"] or "").strip().casefold(), []).append(e)
    for group in seen.values():
        if len(group) > 1:
            out.append(_sys("same-name", "warning",
                            "%d enabled scripts are called \"%s\": %s." % (
                                len(group), group[0]["name"],
                                ", ".join("#%s" % g["id"] for g in group)), [g["id"] for g in group]))
    for a, b in zip(entries, entries[1:]):
        if not a["disabled"] and b["disabled"] and a["type"] != "Divider" and b["type"] != "Divider" \
                and _stem(a["name"]) == _stem(b["name"]):
            out.append(_sys("leftover-copy", "hint",
                            "\"%s\" (#%s, on) is followed by \"%s\" (#%s, off): the off one looks like "
                            "a left-over copy." % (a["name"], a["id"], b["name"], b["id"]),
                            [a["id"], b["id"]]))
    writers = {}
    for e in enabled:
        target, names = _assigned_params(e, codes.get(e["id"], ""))
        if target:
            for n in names:
                writers.setdefault((target, n), []).append(e)
    clashes = {}            # one line per set of scripts, however many parameters they share
    for (target, pname), group in sorted(writers.items()):
        if len(group) > 1:
            group = sorted(group, key=lambda g: g["ordinal"])
            key = (target, tuple(g["id"] for g in group))
            clashes.setdefault(key, (group, []))[1].append(pname)
    for (target, _ids), (group, pnames) in clashes.items():
        out.append(_sys("same-parameter-same-target", "warning",
                        "%s %s assigned for \"%s\" by %s. Possible conflict: the later one (#%s) wins." % (
                            ", ".join(pnames), "is" if len(pnames) == 1 else "are", target,
                            " and ".join("\"%s\" (#%s)" % (g["name"], g["id"]) for g in group),
                            group[-1]["id"]), [g["id"] for g in group]))
    for i, e in enumerate(entries):
        if e["type"] != "Divider" or e["disabled"]:
            continue
        below = []
        for nxt in entries[i + 1:]:
            if nxt["type"] == "Divider":
                break
            below.append(nxt)
        if not any(not x["disabled"] for x in below):
            out.append(_sys("empty-divider", "hint",
                            "Divider \"%s\" (#%s) has no enabled script below it." % (e["name"], e["id"]),
                            [e["id"]]))
    if entries and not any(e["disabled"] for e in entries):
        out.append(_sys("no-disabled-exported", "hint",
                        "The export holds no disabled scripts, so the left-over-copy check could not "
                        "run. Export with `scripts --all` for the full check.", []))
    return out


# ---------------------------------------------------------------------------- review
def review(ws):
    """Read the exported files and return {"scripts": [...], "system": [...], "totals": {...}}."""
    index_path = Path(ws.scripts_dir) / "index.json"
    entries = ws.load_json(index_path, None)
    if entries is None:
        return {"scripts": [], "system": [_sys("no-export", "error",
                "No exported scripts yet. Run `live.py scripts` first.")],
                "totals": {"scripts": 0, "enabled": 0, "disabled": 0, "by_type": {}, "by_language": {},
                           "error": 1, "warning": 0, "hint": 0, "note": 0}}
    entries = sorted(entries, key=lambda e: e["ordinal"])
    codes = {}
    for e in entries:
        try:
            with open(Path(ws.scripts_dir) / e["file"], encoding="utf-8", newline="") as fh:
                codes[e["id"]] = fh.read()
        except OSError:
            codes[e["id"]] = ""
    known_mod, lint_js, lint_m = _import_cvucs()
    known_obj = known_mod.Known.from_data()
    scripts = []
    for e in entries:
        code = codes[e["id"]]
        own_probe = bool(e.get("created_by_kit")) and (e["name"] or "").startswith("cv-ucs-kit probe")
        skip = e["type"] == "Divider" or own_probe      # the tool's own probe is not the user's work
        findings = [] if skip else _lint(known_obj, lint_js, lint_m, e, code)
        scripts.append({"id": e["id"], "name": e["name"], "language": e["language"],
                        "type": e["type"], "disabled": e["disabled"],
                        "findings": findings, "notes": [] if own_probe else _script_notes(e, code)})
    system = _system_checks(entries, codes)
    totals = {"scripts": len(entries), "enabled": sum(1 for e in entries if not e["disabled"]),
              "disabled": sum(1 for e in entries if e["disabled"]), "by_type": {}, "by_language": {},
              "error": 0, "warning": 0, "hint": 0, "note": 0}
    for e in entries:
        totals["by_type"][e["type"]] = totals["by_type"].get(e["type"], 0) + 1
        totals["by_language"][e["language"]] = totals["by_language"].get(e["language"], 0) + 1
    for item in system + [x for s in scripts for x in s["findings"] + s["notes"]]:
        totals[item["severity"]] = totals.get(item["severity"], 0) + 1
    return {"scripts": scripts, "system": system, "totals": totals}


def _worst(script):
    items = script["findings"] + script["notes"]
    return tuple(-sum(1 for x in items if x["severity"] == s) for s in ("error", "warning", "hint", "note"))


def format_review(result, limit=None):
    """Readable text, worst first. `limit` caps the number of scripts listed."""
    t = result["totals"]
    lines = ["Review: %d scripts (%d on, %d off); %d errors, %d warnings, %d hints." % (
        t["scripts"], t["enabled"], t["disabled"], t["error"], t["warning"], t["hint"]),
        "By type: " + (", ".join("%s %d" % kv for kv in sorted(t["by_type"].items())) or "none"),
        "By language: " + (", ".join("%s %d" % kv for kv in sorted(t["by_language"].items())) or "none")]
    if result["system"]:
        lines += ["", "System:"]
        for it in sorted(result["system"], key=lambda x: SEV_RANK[x["severity"]]):
            lines.append("  %s [%s] %s" % (it["severity"], it["code"], it["message"]))
    with_items = [s for s in result["scripts"] if s["findings"] or s["notes"]]
    with_items.sort(key=lambda s: (_worst(s), s["name"] or ""))
    shown = with_items if limit is None else with_items[:max(0, int(limit))]
    for s in shown:
        lines += ["", "#%s %s [%s]%s" % (s["id"], s["name"], s["language"], " (off)" if s["disabled"] else "")]
        items = s["findings"] + s["notes"]
        for x in sorted(items, key=lambda x: (SEV_RANK[x["severity"]], x["line"] or 0)):
            where = "line %d: " % x["line"] if x["line"] else ""
            lines.append("  %s%s [%s] %s" % (where, x["severity"], x.get("code") or x.get("rule"), x["message"]))
    if len(with_items) > len(shown):
        lines += ["", "... %d more scripts with findings (raise --limit)." % (len(with_items) - len(shown))]
    clean = len(result["scripts"]) - len(with_items)
    if clean:
        lines += ["", "%d scripts have no findings." % clean]
    return "\n".join(lines)
