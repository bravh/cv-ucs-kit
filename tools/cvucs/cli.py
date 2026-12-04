"""Command line interface: python tools/ucs.py <command> ..."""
import argparse
import json
import sys

from . import lookup, search, store
from .known import Known

EXIT_OK, EXIT_LINT, EXIT_USAGE = 0, 1, 2


def _force_utf8():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def _print(text=""):
    sys.stdout.write(text + "\n")


def _json(obj):
    _print(json.dumps(obj, ensure_ascii=False, indent=2))


def _not_found(args, query, pool):
    near = search.nearest(query, pool)
    if args.json:
        _json({"query": query, "matches": [], "nearest": near})
    else:
        _print('No match for "%s".' % query)
        if near:
            _print("Nearest: " + ", ".join(near))
    return EXIT_USAGE


def _query(args, parser):
    q = " ".join(getattr(args, "words", []) or []).strip()
    if not q:
        parser.error("a query is required")
    return q


# -------------------------------------------------------------- commands
def cmd_param(args, parser):
    q = _query(args, parser)
    hits = lookup.param_search(q, args.limit)
    if not hits:
        return _not_found(args, q, lookup.param_pool())
    if args.json:
        _json({"query": q, "matches": [it for _t, it in hits]})
        return EXIT_OK
    top_tier, top = hits[0]
    if len(hits) == 1 or top_tier == 0:
        _print(lookup.format_param_full(top))
        rest = hits[1:]
        if rest:
            _print("")
            _print("Also matching:")
            for _t, it in rest:
                _print("  " + lookup.format_param_line(it))
    else:
        for _t, it in hits:
            _print(lookup.format_param_line(it))
        _print("")
        _print("Query the exact name for details, e.g.: ucs.py param %s" % top["name"])
    return EXIT_OK


def cmd_part(args, parser):
    q = _query(args, parser)
    hits = lookup.part_search(q, args.limit)
    nodes = lookup.tree_nodes()
    node_code = lookup.resolve_node(nodes, q)
    exact = any(it["code"].lower() == q.lower() for _t, it in hits)
    if node_code and not exact:
        # containers, openings and operations are real tree objects that the help's
        # part-name list leaves out (DOR, DOR_OPEN, ROUTE ...)
        if args.json:
            d = lookup.tree_json(node_code, nodes[node_code])
            d["in_part_list"] = False
            _json({"query": q, "matches": [d]})
        else:
            _print(lookup.format_node_as_part(node_code, nodes[node_code]))
        return EXIT_OK
    op = lookup.find_operation_name(q)
    if op and not exact:
        if args.json:
            _json({"query": q, "matches": [dict(op, kind="operation name")]})
        else:
            _print(lookup.format_operation_name(op))
        return EXIT_OK
    node_hits = lookup.part_tree_search(
        q, nodes, [it["code"] for _t, it in hits], args.limit)
    if not hits and not node_hits:
        return _not_found(args, q, lookup.part_pool() + list(nodes)
                          + [o["name"] for o in lookup.operation_names()])
    if args.json:
        out = []
        for _t, it in hits:
            d = dict(it)
            info = lookup.part_tree_info(it["code"], nodes)
            if info:
                d["tree"] = info
            out.append(d)
        out.extend(lookup.node_part_json(c, n) for _t, c, n in node_hits)
        _json({"query": q, "matches": out})
        return EXIT_OK
    if not hits:
        # only job-tree objects match (containers, openings ...)
        top_tier, code, node = node_hits[0]
        if len(node_hits) == 1 or top_tier == 0:
            _print(lookup.format_node_as_part(code, node))
            rest = node_hits[1:]
            if rest:
                _print("")
                _print("Also matching:")
                for _t, c, n in rest:
                    _print("  " + lookup.format_node_line(c, n))
        else:
            for _t, c, n in node_hits:
                _print(lookup.format_node_line(c, n))
            _print("")
            _print("Query the exact code for details, e.g.: ucs.py part %s" % code)
        return EXIT_OK
    top_tier, top = hits[0]
    if (len(hits) == 1 and not node_hits) or top_tier == 0:
        _print(lookup.format_part_full(top, lookup.part_tree_info(top["code"], nodes)))
        if len(hits) > 1 or node_hits:
            _print("")
            _print("Also matching:")
            for _t, it in hits[1:]:
                _print("  " + lookup.format_part_line(it))
            for _t, c, n in node_hits:
                _print("  " + lookup.format_node_line(c, n))
    else:
        for _t, it in hits:
            _print(lookup.format_part_line(it))
        for _t, c, n in node_hits:
            _print(lookup.format_node_line(c, n))
        _print("")
        _print("Query the exact code for details, e.g.: ucs.py part %s" % top["code"])
    return EXIT_OK

def cmd_tree(args, parser):
    q = " ".join(args.words).strip()
    if not q:
        parser.error("a node name is required")
    nodes = store.load("tree").get("nodes", {})
    code = lookup.resolve_node(nodes, q)
    if not code:
        return _not_found(args, q, list(nodes))
    if args.json:
        _json(lookup.tree_json(code, nodes[code], args.all))
    else:
        _print(lookup.format_tree_node(code, nodes[code], args.all))
    return EXIT_OK


def cmd_path(args, parser):
    nodes = store.load("tree").get("nodes", {})
    codes = []
    for name in (args.a, args.b):
        code = lookup.resolve_node(nodes, name)
        if not code:
            return _not_found(args, name, list(nodes))
        codes.append(code)
    a, b = codes
    direction, chains = lookup.find_paths(nodes, a, b, max_paths=getattr(args, "limit", None) and min(args.limit, 5) or 3)
    if not chains:
        if args.json:
            _json({"from": a, "to": b, "paths": []})
        else:
            _print('No path between "%s" and "%s" in the job tree.' % (a, b))
        return EXIT_USAGE
    if args.json:
        _json({"from": a, "to": b, "direction": direction,
               "paths": [{"chain": c, "ucs_path": ".".join(c)} for c in chains]})
    else:
        _print(lookup.format_paths(a, b, direction, chains, nodes))
    return EXIT_OK


def cmd_api(args, parser):
    q = _query(args, parser)
    hits = lookup.api_search(q, args.limit)
    if not hits:
        return _not_found(args, q, lookup.api_pool())
    if args.json:
        _json({"query": q, "matches": [e for _t, e in hits]})
    else:
        exact = [e for _t, e in hits if e["name"].lower() == q.split(".")[-1].lower()]
        if exact:
            for e in exact:
                _print(lookup.format_api_entry(e, full=True))
            related, seen = [], set()
            for _t, e in hits:
                if e in exact:
                    continue
                name = ("%s.%s" % (e["owner"], e["name"])
                        if e["owner"] and e["category"] in ("property", "method")
                        else e["name"])
                if name.lower() not in seen:
                    seen.add(name.lower())
                    related.append(name)
            if related:
                _print("Related: " + ", ".join(related[:8]))
        else:
            for _t, e in hits:
                _print(lookup.format_api_entry(e, full=(len(hits) == 1)))
    return EXIT_OK


def cmd_enum(args, parser):
    doc = store.load("enums")
    tables = {k: v for k, v in doc.items() if isinstance(v, list)}
    notes = doc.get("notes") or {}
    q = " ".join(args.words).strip().lower()
    if not q:
        if args.json:
            _json({"tables": {k: len(v) for k, v in tables.items()}})
        else:
            _print("ID tables (ucs.py enum <table> shows one; ucs.py enum <words> searches all):")
            for k, v in tables.items():
                _print("  %s (%d)" % (k, len(v)))
            if notes.get("_all"):
                _print("Note: " + notes["_all"])
        return EXIT_OK
    key = q.replace(" ", "_")
    if key in tables:
        if args.json:
            _json({"table": key, "note": notes.get(key, ""), "items": tables[key]})
        else:
            _print(key)
            if notes.get(key):
                _print("Note: " + notes[key])
            for it in tables[key]:
                _print("  %s = %s" % (it["id"], it["name"]))
        return EXIT_OK
    words = q.split()
    hits = [(k, it) for k, v in tables.items() for it in v
            if all(w in (k + " " + str(it["name"])).lower() for w in words)]
    if not hits:
        return _not_found(args, q, list(tables) + [str(it["name"]) for v in tables.values() for it in v])
    hits = hits[:args.limit]
    if args.json:
        _json({"query": q, "matches": [{"table": k, "id": it["id"], "name": it["name"]} for k, it in hits]})
    else:
        for k, it in hits:
            _print("%s: %s = %s" % (k, it["id"], it["name"]))
        for k in sorted({k for k, _it in hits}):
            if notes.get(k):
                _print("Note (%s): %s" % (k, notes[k]))
    return EXIT_OK


def cmd_examples(args, parser):
    if args.show:
        try:
            text = lookup.read_example(args.show)
        except FileNotFoundError:
            sys.stderr.write("error: example file not found: %s\n" % args.show)
            return EXIT_USAGE
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
        return EXIT_OK
    q = " ".join(args.words).strip()
    hits = lookup.example_search(q, args.limit)
    if not hits:
        return _not_found(args, q, lookup.example_pool())
    if args.json:
        _json({"query": q, "matches": [it for _t, it in hits]})
    else:
        for _t, it in hits:
            _print(lookup.format_example(it))
    return EXIT_OK


def cmd_lint(args, parser):
    from . import lint_common
    try:
        text = lint_common.read_script(args.file)
    except OSError as exc:
        sys.stderr.write("error: cannot read %s: %s\n" % (args.file, exc.strerror or exc))
        return EXIT_USAGE
    lang = args.lang or lint_common.detect_language(text)
    known = Known.from_data()
    try:
        if lang == "js":
            from . import lint_js
            findings = lint_js.lint_js(text, known)
        else:
            from . import lint_m
            findings = lint_m.lint_m(text, known)
    except ImportError:
        sys.stderr.write("linter for %s scripts is not installed\n"
                         % ("JavaScript" if lang == "js" else "classic UCS"))
        return EXIT_USAGE
    findings = sorted(findings, key=lambda f: (f.line, f.col))
    counts = {"error": 0, "warning": 0, "hint": 0}
    for f in findings:
        counts[f.severity] = counts.get(f.severity, 0) + 1
    failed = counts["error"] > 0 or (args.strict and counts["warning"] > 0)
    if args.json:
        _json({"file": args.file, "language": lang,
               "findings": [{"severity": f.severity, "rule": f.rule, "line": f.line,
                             "col": f.col, "message": f.message,
                             "suggestions": list(f.suggestions or [])} for f in findings],
               "errors": counts["error"], "warnings": counts["warning"],
               "hints": counts["hint"]})
    else:
        for f in findings:
            line = "%s:%d:%d: %s [%s] %s" % (args.file, f.line, f.col, f.severity, f.rule, f.message)
            if f.suggestions:
                line += " (did you mean: %s)" % ", ".join(f.suggestions)
            _print(line)
        _print("%s: %d error(s), %d warning(s), %d hint(s) [%s]" % (
            args.file, counts["error"], counts["warning"], counts["hint"], lang))
    return EXIT_LINT if failed else EXIT_OK


def cmd_intro(args, parser):
    from . import intro
    if args.json:
        _json(intro.points())
    else:
        _print(intro.text())
    return EXIT_OK


# ---------------------------------------------------------------- parser
def build_parser():
    fmt = argparse.RawDescriptionHelpFormatter
    top = argparse.ArgumentParser(
        prog="ucs.py", formatter_class=fmt,
        description="Cabinet Vision UCS kit (beta): look up parameters, parts, the object "
                    "tree, the script API and examples, and lint scripts.",
        epilog="Example: python tools/ucs.py param _BD\n"
               "Exit codes: 0 found / lint clean, 1 lint errors, 2 not found or usage error.\n"
               "Beta: a clean lint and a found name are not proof that a script works. "
               "Cabinet Vision is the only real test.")
    from . import __version__
    top.add_argument("--version", action="version", version="cv-ucs-kit " + __version__)
    sub = top.add_subparsers(dest="cmd", metavar="command")
    jp = argparse.ArgumentParser(add_help=False)
    jp.add_argument("--json", action="store_true", help="machine-readable JSON on stdout")
    lp = argparse.ArgumentParser(add_help=False)
    lp.add_argument("--limit", type=int, default=10, metavar="N",
                    help="maximum number of matches (default 10)")
    parsers = {}

    def add(name, func, help_, example, parents, words=True):
        p = sub.add_parser(name, help=help_, description=help_, parents=parents,
                           formatter_class=fmt, epilog="Example: " + example)
        p.set_defaults(func=func)
        if words:
            p.add_argument("words", nargs="*", metavar="WORDS")
        parsers[name] = p
        return p

    add("param", cmd_param, "Look up system and material parameters by name or words.",
        "python tools/ucs.py param base cabinet depth", [jp, lp])
    add("part", cmd_part, "Look up internal part names by code or display name.",
        "python tools/ucs.py part left end", [jp, lp])
    p = add("tree", cmd_tree, "Show a job-tree node: kind, parents, children, parameters.",
            "python tools/ucs.py tree DOR", [jp, lp])
    p.add_argument("--all", action="store_true", help="show all parameters, not the top 25")
    p = add("path", cmd_path, "The usual parent-to-child chain(s) between two tree nodes, most common first.",
            "python tools/ucs.py path Cab PULL", [jp, lp], words=False)
    p.add_argument("a", metavar="A")
    p.add_argument("b", metavar="B")
    add("api", cmd_api, "Search the JS object model and UCS:M functions, statements, value types.",
        "python tools/ucs.py api GetParameterValue", [jp, lp])
    add("enum", cmd_enum, "ID tables: cabinet classes and types, end types, operation types, UCS types.",
        "python tools/ucs.py enum assembly_class   |   enum tall", [jp, lp])
    p = add("examples", cmd_examples, "Find example scripts (no words lists them all).",
            "python tools/ucs.py examples door pull   |   examples --show FILE", [jp, lp])
    p.add_argument("--show", metavar="FILE", help="print the example file")
    p = add("lint", cmd_lint, "Lint a UCS:M or UCS:JS script file.",
            "python tools/ucs.py lint my_script.ucs --strict", [jp], words=False)
    p.add_argument("file", metavar="FILE")
    p.add_argument("--lang", choices=("m", "js"), help="force the language (default: detect)")
    p.add_argument("--strict", action="store_true", help="exit 1 on warnings too")
    add("intro", cmd_intro, "What to tell the user before the first piece of work: how working "
                            "with you goes. Say it once, in the user's language.",
        "python tools/ucs.py intro", [jp], words=False)
    return top, parsers


def main(argv):
    _force_utf8()
    top, parsers = build_parser()
    try:
        args = top.parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else EXIT_USAGE
    if not getattr(args, "func", None):
        top.print_help(sys.stderr)
        return EXIT_USAGE
    try:
        return args.func(args, parsers[args.cmd])
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else EXIT_USAGE
    except (FileNotFoundError, ValueError) as exc:
        sys.stderr.write("error: %s\n" % exc)
        return EXIT_USAGE
