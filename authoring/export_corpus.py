#!/usr/bin/env python3
"""Export the owner's real UCS scripts to a local, git-ignored corpus (regression material).

    python authoring/export_corpus.py --sql "localhost\\CV26" --packages "<PKGS dir>" --out authoring/corpus

Sources
  * SQL Server table dbo.UCS (READ-ONLY, SELECT only) through sqlcmd. nvarchar(max) is moved
    as base64 of its UTF-16LE bytes (CAST(Code AS varbinary(max))), which is immune to
    codepage, newline, pipe, quote and width problems; decoded here.
  * *.pkg files (ZIP) holding N.ucs members in the "UCS CxConstruction Unicode
    Import/Export File - Version 8" text format (UTF-16 key / length / value records).

Writes  <out>/db/<ID>.ucs + db/index.json, <out>/pkg/<package>__<member>.ucs + pkg/index.json,
and <out>/STATS.md (vocabulary report). Python standard library only.
Never run by the shipped tools; only authoring/ may touch databases and outside paths.
"""
import argparse
import base64
import collections
import io
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile

SEP = "|"


# ----------------------------------------------------------------------------- SQL

def find_sqlcmd(explicit):
    if explicit:
        return explicit
    p = shutil.which("sqlcmd") or shutil.which("SQLCMD.EXE")
    if p:
        return p
    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    root = os.path.join(pf, "Microsoft SQL Server", "Client SDK", "ODBC")
    if os.path.isdir(root):
        for ver in sorted(os.listdir(root), reverse=True):
            cand = os.path.join(root, ver, "Tools", "Binn", "SQLCMD.EXE")
            if os.path.isfile(cand):
                return cand
    raise SystemExit("sqlcmd not found: put it on PATH or pass --sqlcmd")


def run_sql(sqlcmd, server, query):
    """Run a SELECT; return stdout lines. -y 0 = no width limit on (n)varchar(max)."""
    if not re.match(r"^\s*(SET NOCOUNT ON;\s*)?SELECT\b", query, re.I):
        raise ValueError("read-only exporter: SELECT only")
    import tempfile
    body = "SET NOCOUNT ON;\n" + re.sub(r"^\s*SET NOCOUNT ON;\s*", "", query, flags=re.I) + "\n"
    with tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False, encoding="ascii") as tf:
        tf.write(body)  # query text is pure ASCII; avoids Windows command-line quoting of "
        qpath = tf.name
    try:
        cmd = [sqlcmd, "-S", server, "-E", "-d", "CVData", "-y", "0", "-s", SEP, "-b", "-I", "-i", qpath]
        r = subprocess.run(cmd, capture_output=True)
    finally:
        os.unlink(qpath)
    out = r.stdout.decode("ascii", "replace")
    if r.returncode != 0:
        raise SystemExit("sqlcmd failed (%d): %s\n%s" % (r.returncode, out[:500], r.stderr.decode("utf-8", "replace")[:500]))
    lines = out.splitlines()
    # -h and -y are mutually exclusive: drop the header line and the dashes line ourselves
    for k, ln in enumerate(lines):
        if ln and set(ln.replace(SEP, "")) == {"-"}:
            lines = lines[k + 1:]
            break
    return [ln for ln in lines if ln.strip()]


B64 = "CAST('' AS XML).value('xs:base64Binary(sql:column(\"%s\"))','varchar(max)')"


def b64col(col):
    return B64 % col


def export_db(sqlcmd, server, outdir):
    q = (
        "SELECT u.ID, u.UCSTypeID, ISNULL(t.Name,''), ISNULL(u.MacroType,0), ISNULL(u.Disabled,0), "
        "ISNULL(u.PreBuild,0), x.bn, x.ba, x.bc "
        "FROM dbo.UCS u LEFT JOIN dbo.refUCSType t ON t.ID = u.UCSTypeID "
        "CROSS APPLY (SELECT CAST(ISNULL(u.Name,N'') AS varbinary(max)) AS n, "
        "CAST(ISNULL(u.AssemblyName,N'') AS varbinary(max)) AS a, "
        "CAST(ISNULL(u.Code,N'') AS varbinary(max)) AS c) y "
        "CROSS APPLY (SELECT " + b64col("y.n") + " AS bn, " + b64col("y.a") + " AS ba, "
        + b64col("y.c") + " AS bc) x ORDER BY u.ID"
    )
    rows = run_sql(sqlcmd, server, q)
    ref = {}
    for ln in run_sql(sqlcmd, server, "SELECT ID, LEN(Code), ISNULL(DATALENGTH(Code),0) FROM dbo.UCS ORDER BY ID"):
        i, l, d = [x.strip() for x in ln.split(SEP)]
        ref[int(i)] = (0 if l == "NULL" else int(l), int(d))
    os.makedirs(os.path.join(outdir, "db"), exist_ok=True)
    index, problems = [], []
    for ln in rows:
        f = [x.strip() for x in ln.split(SEP)]
        if len(f) != 9:
            problems.append("unparsable row: " + ln[:80])
            continue
        sid, tid, tname, mt, dis, pre, bn, ba, bc = f
        sid = int(sid)
        dec = lambda s: base64.b64decode(s).decode("utf-16-le") if s and s != "NULL" else ""
        name, asm, code = dec(bn), dec(ba), dec(bc)
        with open(os.path.join(outdir, "db", "%d.ucs" % sid), "w", encoding="utf-8", newline="") as fh:
            fh.write(code)
        lenq, dl = ref.get(sid, (None, None))
        ok_dl = len(code) * 2 == dl
        ok_len = lenq == len(code.rstrip(" "))
        if not (ok_dl and ok_len):
            problems.append("ID %d: chars=%d LEN=%s DATALENGTH/2=%s" % (sid, len(code), lenq, None if dl is None else dl / 2))
        index.append({"id": sid, "name": name, "type": tname, "macro_type": int(mt),
                      "disabled": dis not in ("0", "False"), "prebuild": pre not in ("0", "False"),
                      "assembly_name": asm, "length": len(code)})
    write_json(os.path.join(outdir, "db", "index.json"), index)
    return index, problems, ref


# ----------------------------------------------------------------------------- packages

HEBREW = re.compile("[\u05d0-\u05ea]")
LATIN_RUN = re.compile("[\u00e0-\u00fa]{2,}")


def fix_mojibake(s):
    """cp1255 bytes that were widened as Latin-1 -> real Hebrew. Run-based and conservative."""
    n = [0]

    def rep(m):
        try:
            d = m.group(0).encode("latin-1").decode("cp1255")
        except (UnicodeEncodeError, UnicodeDecodeError):
            return m.group(0)
        if all("\u05d0" <= c <= "\u05ea" for c in d):
            n[0] += 1
            return d
        return m.group(0)

    return LATIN_RUN.sub(rep, s), n[0]


def parse_ucs_text(t):
    """Parse the key/length/value text. Returns (records, error). records = list of dict."""
    lines_hdr = t.split("\n", 3)
    if not lines_hdr[0].startswith("UCS CxConstruction"):
        return None, "bad header"
    p = t.find("\nUCS\n")
    if p < 0:
        return None, "no UCS section"
    p += 5

    def line():
        nonlocal p
        q = t.index("\n", p)
        s = t[p:q]
        p = q + 1
        return s

    nrec, nfld = int(line()), int(line())
    recs = []
    for _ in range(nrec):
        rec = {}
        for _ in range(nfld):
            key = line()
            ln = int(line())
            rec[key] = t[p:p + ln]
            p += ln
            if t[p:p + 1] != "\n":
                return None, "length mismatch at key %s" % key
            p += 1
        recs.append(rec)
    return recs, None


def safe(s):
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", s)


def export_pkgs(pkgdir, outdir):
    os.makedirs(os.path.join(outdir, "pkg"), exist_ok=True)
    index, problems = [], []
    stats = collections.Counter()
    for pf in sorted(os.listdir(pkgdir)):
        if not pf.lower().endswith(".pkg"):
            continue
        stem = os.path.splitext(pf)[0]
        try:
            z = zipfile.ZipFile(os.path.join(pkgdir, pf))
        except zipfile.BadZipFile:
            problems.append("%s: not a zip" % pf)
            continue
        for member in sorted(z.namelist(), key=lambda m: (len(m), m)):
            if not member.lower().endswith(".ucs"):
                continue
            raw = z.read(member)
            try:
                t = raw.decode("utf-16")
            except UnicodeDecodeError:
                problems.append("%s/%s: utf-16 decode failed" % (pf, member))
                continue
            recs, err = parse_ucs_text(t)
            if err:
                problems.append("%s/%s: %s" % (pf, member, err))
                continue
            mstem = os.path.splitext(os.path.basename(member))[0]
            for k, rec in enumerate(recs):
                code, nfix = fix_mojibake(rec.get("Code", ""))
                name, nfix2 = fix_mojibake(rec.get("Name", ""))
                stats["mojibake_runs_fixed"] += nfix + nfix2
                if "\ufffd" in code:
                    stats["scripts_with_U+FFFD"] += 1
                fname = "%s__%s%s.ucs" % (safe(stem), safe(mstem), "" if k == 0 else "_%d" % k)
                with open(os.path.join(outdir, "pkg", fname), "w", encoding="utf-8", newline="") as fh:
                    fh.write(code)
                toint = lambda k_, d=0: int(rec.get(k_, d) or d) if str(rec.get(k_, "")).lstrip("-").isdigit() else d
                index.append({"file": fname, "package": pf, "name": name, "type_id": toint("UCSTypeID"),
                              "macro_type": toint("MacroType"), "disabled": bool(toint("Disabled")),
                              "prebuild": bool(toint("PreBuild")), "assembly_name": rec.get("AssemblyName", ""),
                              "length": len(code)})
    write_json(os.path.join(outdir, "pkg", "index.json"), index)
    return index, problems, stats


def write_json(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1)
        fh.write("\n")


# ----------------------------------------------------------------------------- STATS

def scan_line(line):
    """Return (code_with_strings_blanked, strings, comment, comment_style, leading_apos_unterminated).
    Strings are '...' or "..."; ';' and '//' start a remark outside strings."""
    code, strings, i, n = [], [], 0, len(line)
    comment, style = None, None
    stripped = line.lstrip()
    lead_apos_open = False
    if stripped.startswith("'"):
        # does the line-leading quote terminate?
        if stripped.count("'") % 2 == 1:
            lead_apos_open = True
    while i < n:
        c = line[i]
        if c in "'\"":
            j = line.find(c, i + 1)
            if j < 0:
                strings.append(line[i + 1:])
                code.append(" " * (n - i))
                i = n
                break
            strings.append(line[i + 1:j])
            code.append(c + " " * (j - i - 1) + c)
            i = j + 1
            continue
        if c == ";":
            comment, style = line[i:], ";"
            break
        if c == "/" and line[i:i + 2] == "//":
            comment, style = line[i:], "//"
            break
        if c == "#" and (i == 0 or line[i - 1].isspace()):
            comment, style = line[i:], "#"
            break
        code.append(c)
        i += 1
    return "".join(code), strings, comment, style, lead_apos_open


KEYWORD_PATTERNS = [
    ("end if", r"\bend\s+if\b"), ("endif", r"\bendif\b"),
    ("else if", r"\belse\s+if\b"), ("elseif", r"\belseif\b"), ("elif", r"\belif\b"),
    ("else", r"\belse\b"), ("if", r"\bif\b"), ("then", r"\bthen\b"),
    ("while", r"\bwhile\b"), ("do", r"\bdo\b"), ("end while", r"\bend\s+while\b"),
    ("endwhile", r"\bendwhile\b"), ("wend", r"\bwend\b"), ("loop", r"\bloop\b"),
    ("exit", r"\bexit\b"), ("exit while", r"\bexit\s+while\b"), ("return", r"\breturn\b"),
    ("public", r"\bpublic\b"), ("delete", r"\bdelete\b"), ("for each", r"\bfor\s+each\b"),
    ("for", r"\bfor\b(?!\s+each)"), ("next", r"\bnext\b"), ("dim", r"\bdim\b"),
    ("as new", r"\bas\s+new\b"), ("as", r"\bas\b(?!\s+new)"), ("select case", r"\bselect\s+case\b"),
    ("break", r"\bbreak\b"), ("continue", r"\bcontinue\b"), ("goto", r"\bgoto\b"),
    ("end", r"\bend\b(?!\s+(if|while|for|sub|function))"), ("null", r"\bnull\b"),
    ("true", r"\btrue\b"), ("false", r"\bfalse\b"), ("this", r"\bthis\b"),
    ("print", r"\bprint\b"), ("call", r"\bcall\b"), ("let", r"\blet\b"), ("set", r"\bset\b"),
    ("sub", r"\bsub\b"), ("function", r"\bfunction\b"),
]
OP_RE = re.compile(r":=|==|!=|<>|<=|>=|\+=|-=|\*=|/=|&&|\|\||=|<|>|&|\||!|\+|-|\*|/|\^|%")
WORD_OPS = re.compile(r"\b(and|or|not|xor|mod)\b")
TAG_RE = re.compile(r"([\w}\])])\s*<([A-Za-z]\w*)>")
FOREACH_RE = re.compile(r"^\s*for\s+each\s+(.+?)\s+(\w+)\s*$", re.I)
DIM_RE = re.compile(r"^\s*dim\s+.*?\bas\s+new\s+(\w+)", re.I)
CALL_RE = re.compile(r"\b([A-Za-z_]\w*)\s*\(")
LEAD_RE = re.compile(r"^\s*([A-Za-z_]\w*)")
BRACE_RE = re.compile(r"\{[^{}\n]*\}")
CTRL = {"if", "while", "and", "or", "not", "then", "elseif", "xor", "mod", "for", "return", "else"}


def table(counter, header, limit=None, examples=None):
    out = ["| %s | count |" % header, "|---|---|"]
    for k, v in counter.most_common(limit):
        out.append("| `%s` | %d |" % (str(k).replace("|", "\\|"), v))
    if not counter:
        out.append("| (none) | 0 |")
    return "\n".join(out)


def stats_m(items):
    """items: list of (label, text)."""
    foreach_cls, foreach_unmatched = collections.Counter(), []
    tags, dimcls, dim_unmatched = collections.Counter(), collections.Counter(), []
    kw = collections.Counter()
    funcs, ctrl_paren = collections.Counter(), collections.Counter()
    ops = collections.Counter()
    eq_cmp, eq_assign = 0, 0
    comment_cnt, comment_ex = collections.Counter(), collections.defaultdict(list)
    braces_ex, braces_in, braces_out = [], 0, 0
    lead = collections.Counter()
    dq = 0
    unmatched_apos = 0
    for label, text in items:
        for ln_no, raw in enumerate(text.split("\n"), 1):
            line = raw.rstrip("\r")
            if not line.strip():
                continue
            code, strings, comment, style, lead_open = scan_line(line)
            ls = line.lstrip()
            if ls.startswith("'"):
                key = "' (line start, unterminated)" if lead_open else "' (line start, balanced string)"
                comment_cnt[key] += 1
                if len(comment_ex[key]) < 3:
                    comment_ex[key].append("%s:%d: %s" % (label, ln_no, ls[:100]))
            if comment is not None:
                cs = comment.lstrip()
                at_start = not code.strip()
                key = "%s %s" % (style, "(line start)" if at_start else "(after code)")
                comment_cnt[key] += 1
                if style != ";" and len(comment_ex[key]) < 3:
                    comment_ex[key].append("%s:%d: %s" % (label, ln_no, line.strip()[:100]))
            if '"' in code:
                dq += 1
            for br in BRACE_RE.finditer(line):
                inside = br.start() >= 0 and any(br.group(0) in s for s in strings)
                if inside:
                    braces_in += 1
                else:
                    braces_out += 1
            if BRACE_RE.search(line) and len(braces_ex) < 5 and len({e[0] for e in braces_ex}) == len(braces_ex) \
                    and label not in {e[0] for e in braces_ex}:
                braces_ex.append((label, ln_no, line.strip()[:110]))
            cl = code.lower()
            m = FOREACH_RE.match(cl)
            if cl.strip().startswith("for each") or re.match(r"^\s*for\s+each\b", cl):
                if m:
                    foreach_cls[m.group(2)] += 1
                elif len(foreach_unmatched) < 10:
                    foreach_unmatched.append("%s:%d: %s" % (label, ln_no, line.strip()[:100]))
            if re.match(r"^\s*dim\b", cl):
                m2 = DIM_RE.match(cl)
                if m2:
                    dimcls[m2.group(1)] += 1
                elif len(dim_unmatched) < 10:
                    dim_unmatched.append("%s:%d: %s" % (label, ln_no, line.strip()[:100]))
            for t in TAG_RE.finditer(code):
                tags[t.group(2).lower()] += 1
            code_nt = TAG_RE.sub(lambda mm: mm.group(1) + " ", code)
            code_nt = re.sub(r"<[A-Za-z]\w*>", " ", code_nt)
            for name, pat in KEYWORD_PATTERNS:
                c = len(re.findall(pat, cl))
                if c:
                    kw[name] += c
            for mm in CALL_RE.finditer(cl):
                nm = mm.group(1)
                (ctrl_paren if nm in CTRL else funcs)[nm] += 1
            for op in OP_RE.findall(code_nt):
                ops[op] += 1
            for w in WORD_OPS.findall(cl):
                ops[w] += 1
            n_eq = len(re.findall(r"(?<![:=!<>+\-*/])=(?!=)", code_nt))
            if n_eq:
                if re.match(r"^\s*(if|elseif|else\s+if|while)\b", cl):
                    eq_cmp += n_eq
                else:
                    eq_assign += n_eq
            mm = LEAD_RE.match(cl)
            if mm and not code_nt[mm.end():].lstrip().startswith(("=", ":=", "<")):
                lead[mm.group(1)] += 1
    ops["(bare `=` on if/while lines)"] = eq_cmp
    ops["(bare `=` elsewhere, assignment)"] = eq_assign
    return {
        "foreach": foreach_cls, "foreach_unmatched": foreach_unmatched, "tags": tags, "dim": dimcls,
        "dim_unmatched": dim_unmatched, "kw": kw, "funcs": funcs, "ctrl_paren": ctrl_paren, "ops": ops,
        "comments": comment_cnt, "comment_ex": comment_ex, "braces_ex": braces_ex,
        "braces_in": braces_in, "braces_out": braces_out, "lead": lead, "dq_lines": dq,
    }


JS_OBJ_RE = re.compile(r"\b(_this|_cab|_cvSystem|_cvMath|_cvString)\.([A-Za-z_]\w*)")
JS_CONST_RE = re.compile(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b|\b[A-Z]{3,}\b")


def strip_js_comments_strings(text):
    out = io.StringIO()
    i, n, keep_str = 0, len(text), False
    while i < n:
        c = text[i]
        if text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
            continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            out.write(" ")
            i = n if j < 0 else j + 2
            continue
        if c in "'\"`":
            j = i + 1
            while j < n and text[j] != c and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            out.write(c + c)
            i = j + 1
            continue
        out.write(c)
        i += 1
    return out.getvalue()


def stats_js(items):
    members, consts = collections.defaultdict(collections.Counter), collections.Counter()
    for _label, text in items:
        clean = strip_js_comments_strings(text)
        for m in JS_OBJ_RE.finditer(clean):
            members[m.group(1)][m.group(2)] += 1
        for m in JS_CONST_RE.finditer(clean):
            consts[m.group(0)] += 1
    return members, consts


def section(title, items, label):
    md = ["", "## %s" % title, "", "Scripts analysed: %d" % len(items), ""]
    if not items:
        md.append("(none)")
        return md
    s = stats_m(items)
    md += ["### (a) `For Each <names> <class>` classes (case-insensitive)", "", table(s["foreach"], "class"), ""]
    if s["foreach_unmatched"]:
        md += ["`For Each` lines not matching `<names> <class>`:", ""] + ["- `%s`" % x for x in s["foreach_unmatched"]] + [""]
    md += ["### (b) `<tag>` after an identifier outside quotes", "", table(s["tags"], "tag"), ""]
    md += ["### (c) `Dim ... As New <Class>` classes", "", table(s["dim"], "class"), ""]
    if s["dim_unmatched"]:
        md += ["`Dim` lines not of the form `Dim ... As New X`:", ""] + ["- `%s`" % x for x in s["dim_unmatched"]] + [""]
    md += ["### (d) Block keywords as written (lower-cased, counted per occurrence outside strings/comments)", "", table(s["kw"], "keyword"), ""]
    md += ["Line-leading words that are not assignments (statement leaders):", "", table(s["lead"], "word", 60), ""]
    md += ["### (e) Function-call names `Name(` outside strings/comments", "", table(s["funcs"], "name"), ""]
    md += ["Control words directly followed by `(`:", "", table(s["ctrl_paren"], "word"), ""]
    md += ["### (f) Comment styles", "", table(s["comments"], "style"), ""]
    for k, ex in sorted(s["comment_ex"].items()):
        md += ["Examples of `%s`:" % k, ""] + ["- `%s`" % e.replace("`", "'") for e in ex] + [""]
    md += ["Lines containing a double quote outside single-quoted strings: %d" % s["dq_lines"], ""]
    md += ["### (g) Operators (tags removed before counting `<` `>`)", "", table(s["ops"], "operator"), ""]
    md += ["### (h) `{...}` substitution", "",
           "Occurrences inside quoted strings: %d; outside strings: %d" % (s["braces_in"], s["braces_out"]), "",
           "Examples:", ""] + ["- `%s:%d: %s`" % e for e in s["braces_ex"]] + [""]
    return md


def build_stats(db_index, outdir, pkg_index):
    def load(sub, entries, keyf):
        res = []
        for e in entries:
            p = os.path.join(outdir, sub, keyf(e))
            with open(p, encoding="utf-8", newline="") as fh:
                res.append((keyf(e), fh.read()))
        return res

    db0 = load("db", [e for e in db_index if e["macro_type"] == 0], lambda e: "%d.ucs" % e["id"])
    db1 = load("db", [e for e in db_index if e["macro_type"] == 1], lambda e: "%d.ucs" % e["id"])
    pk0 = load("pkg", [e for e in pkg_index if e["macro_type"] == 0], lambda e: e["file"])
    pk1 = load("pkg", [e for e in pkg_index if e["macro_type"] == 1], lambda e: e["file"])
    md = ["# Corpus vocabulary report", "",
          "Generated by `authoring/export_corpus.py`. Local only (git-ignored). Counts are over lines outside strings and comments unless stated.",
          "Strings are `'...'` or `\"...\"`; remarks start with `;` (or `//`, `#`) outside strings.", ""]
    md += section("DB scripts, UCS:M (macro_type 0)", db0, "db")
    md += section("Package scripts, UCS:M (macro_type 0)", pk0, "pkg")
    for title, items in (("DB scripts, UCS:JS (macro_type 1)", db1), ("Package scripts, UCS:JS (macro_type 1)", pk1)):
        md += ["", "## %s - (i) members and constants" % title, "", "Scripts analysed: %d" % len(items), ""]
        mem, cons = stats_js(items)
        for obj in ("_this", "_cab", "_cvSystem", "_cvMath", "_cvString"):
            md += ["### `%s.X` members" % obj, "", table(mem.get(obj, collections.Counter()), "member"), ""]
        md += ["### ALL_CAPS constants", "", table(cons, "constant"), ""]
    with open(os.path.join(outdir, "STATS.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(md) + "\n")


# ----------------------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sql", help=r"SQL Server instance, e.g. localhost\CV26 (database CVData, read-only)")
    ap.add_argument("--packages", help="folder with *.pkg files")
    ap.add_argument("--out", required=True, help="output folder (git-ignored corpus)")
    ap.add_argument("--sqlcmd", help="path to sqlcmd (default: PATH)")
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    db_index, pkg_index = [], []
    if a.sql:
        sq = find_sqlcmd(a.sqlcmd)
        db_index, problems, ref = export_db(sq, a.sql, a.out)
        print("DB scripts written: %d (SQL rows: %d)" % (len(db_index), len(ref)))
        print("DB integrity problems: %d" % len(problems))
        for p in problems:
            print("  " + p)
        if db_index:
            mx = max(e["length"] for e in db_index)
            print("Longest exported body: %d chars; SQL MAX(LEN): %d" % (mx, max(v[0] for v in ref.values())))
    else:
        p = os.path.join(a.out, "db", "index.json")
        if os.path.isfile(p):
            db_index = json.load(open(p, encoding="utf-8"))
    if a.packages:
        pkg_index, problems, st = export_pkgs(a.packages, a.out)
        print("Package scripts written: %d" % len(pkg_index))
        print("Package problems: %d" % len(problems))
        for p in problems:
            print("  " + p)
        print("Package encoding stats: %s" % dict(st))
    else:
        p = os.path.join(a.out, "pkg", "index.json")
        if os.path.isfile(p):
            pkg_index = json.load(open(p, encoding="utf-8"))
    build_stats(db_index, a.out, pkg_index)
    print("Wrote %s" % os.path.join(a.out, "STATS.md"))
    return 0


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    sys.exit(main())
