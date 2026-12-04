"""Command line of the live tool: python tools/live.py <command> ..."""
import argparse
import json
import sys
from pathlib import Path

from .workspace import Workspace

EXIT_OK, EXIT_REFUSED, EXIT_USAGE = 0, 1, 2
KIT = Path(__file__).resolve().parent.parent.parent


BETA_NOTE = ("beta: this kit was measured on one Cabinet Vision 2026 system. Check what it reports, "
             "use --dry-run before a change, and tell the user when something does not match.")


def kit_version():
    """The kit's version, kept in one place (the lookup tool's package)."""
    try:
        from cvucs import __version__
        return __version__
    except Exception:
        return "unknown"


def _force_utf8():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def _out(args, result, text=None):
    """Print a command result: JSON with --json, else the given text or a key: value list."""
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=1, default=str))
        return
    if text is not None:
        print(text)
        return
    print("\n".join(_kv_lines(result)))


def _kv_lines(result, skip=("ok",)):
    """A result as "key: value" lines."""
    lines = []
    for k, v in result.items():
        if k in skip:
            continue
        if isinstance(v, (list, dict)):
            v = json.dumps(v, ensure_ascii=False, default=str)
        lines.append("%s: %s" % (k.replace("_", " "), v))
    return lines


def _db(args, ws):
    from . import db
    cfg = ws.config()
    server = getattr(args, "server", None) or cfg.get("server")
    database = getattr(args, "database", None) or cfg.get("database") or "CVData"
    if not server:
        raise SystemExit("not connected yet: run  python tools/live.py connect")
    return db.Database(server, database)


# ----------------------------------------------------------------------------- commands

def _intro():
    """The kit's introduction for the user (kept with the lookup tool, which works offline)."""
    from cvucs import intro
    return intro


def cmd_intro(args, ws):
    intro = _intro()
    _out(args, intro.points(), intro.text(work_folder=str(ws.root)))
    return EXIT_OK


def cmd_connect(args, ws):
    from . import db
    from .workspace import utc_stamp
    introduced = ws.config().get("introduced")    # None: nobody connected from this folder before
    candidates = [args.server] if args.server else db.discover()
    if not candidates:
        raise SystemExit("no SQL Server instance found on this machine; pass --server HOST\\INSTANCE")
    tried = []
    for server in candidates:
        try:
            info = db.Database(server, args.database).ping()
        except db.DbError as e:
            tried.append("%s: %s" % (server, str(e).splitlines()[0][:120]))
            continue
        ws.ensure()
        from . import drafts
        found = drafts.find_dirs()     # where Cabinet Vision keeps its working copies of scripts
        ws.save_config({"server": server, "database": args.database, drafts.CONFIG_KEY: found,
                        "introduced": introduced or utc_stamp()})
        info["work_folder"] = str(ws.root)
        info["working_copy_folders"] = found
        # first contact: remember what every original looks like, so status can prove
        # later that none of them changed
        from . import ops, probe
        live = db.Database(server, args.database)
        try:
            probe.adopt_probe(ws, live)        # a probe row left by an earlier working folder
        except probe.ProbeError:
            pass
        info["originals_recorded"] = ops.baseline(ws, live)
        info["kit"] = "cv-ucs-kit " + kit_version()
        info["note"] = BETA_NOTE
        info["first_connection"] = not introduced
        if introduced:
            info["introduction"] = ("given on first connection (%s); if this user has not had it "
                                    "from you, print it with: python tools/live.py intro" % introduced)
            _out(args, info)
            return EXIT_OK
        # first connection on this computer: the user has never been told how this works,
        # so the agent gets the introduction now and gives it before anything else
        intro = _intro()
        text = "\n".join(_kv_lines(info) + [
            "", "FIRST CONNECTION ON THIS COMPUTER. Before you do anything else:", "",
            intro.text(work_folder=str(ws.root))])
        info["introduce"] = intro.points()
        _out(args, info, text)
        return EXIT_OK
    sys.stderr.write("could not open database %s on:\n  %s\n" % (args.database, "\n  ".join(tried)))
    return EXIT_USAGE


def cmd_scripts(args, ws):
    from . import review
    index = review.export_scripts(ws, _db(args, ws), include_disabled=args.all)
    lines = ["%d script(s) written to %s" % (len(index), ws.scripts_dir), ""]
    for e in index:
        lines.append("%5s  #%-3s %-6s %-7s %s%s  %s" % (
            e["id"], e["ordinal"], e["type"], e["language"], "off " if e["disabled"] else "on  ",
            "kit " if e.get("created_by_kit") else "    ", e["name"]))
    _out(args, {"ok": True, "folder": str(ws.scripts_dir), "scripts": index}, "\n".join(lines))
    return EXIT_OK


def cmd_review(args, ws):
    from . import review
    if args.refresh or not (ws.scripts_dir / "index.json").exists():
        review.export_scripts(ws, _db(args, ws), include_disabled=True)
    result = review.review(ws)
    _out(args, result, review.format_review(result, limit=args.limit))
    return EXIT_OK


def cmd_show(args, ws):
    row = _db(args, ws).get_script(args.id)
    if row is None:
        sys.stderr.write("no script with id %s\n" % args.id)
        return EXIT_USAGE
    head = {k: v for k, v in row.items() if k not in ("code", "children")}
    head["created_by_kit"] = ws.created(args.id) is not None
    if args.json:
        _out(args, row)
        return EXIT_OK
    for k, v in head.items():
        print("%s: %s" % (k, json.dumps(v, ensure_ascii=False, default=str) if isinstance(v, (list, dict)) else v))
    print("-" * 60)
    print((row.get("code") or "").replace("\r\n", "\n"))
    return EXIT_OK


def cmd_fork(args, ws):
    from . import ops
    _out(args, ops.cmd_fork(ws, _db(args, ws), args.id, name=args.name, dry_run=args.dry_run))
    return EXIT_OK


def cmd_write(args, ws):
    from . import ops
    data = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8-sig")
    _out(args, ops.cmd_write(ws, _db(args, ws), args.id, data, force=args.force, dry_run=args.dry_run))
    return EXIT_OK


def cmd_add(args, ws):
    from . import ops
    data = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8-sig")
    res = ops.cmd_add(ws, _db(args, ws), args.name, data, args.lang, type_name=args.type,
                      apply_class=args.apply_class, apply_to=args.apply_to, prebuild=args.prebuild,
                      on=args.on, force=args.force, dry_run=args.dry_run)
    target = "set by its For Each line" if res["language"] == "UCS:M" else "%s: %s" % (
        res["apply_class"], res["apply_to"])
    lines = ["id: %s" % res["id"], "name: %s" % res["name"], "language: %s" % res["language"],
             "type: %s" % res["type"], "target: %s" % target,
             "state: %s" % ("on" if res["enabled"] else "off"), "position: %s" % res["position"]]
    if res["dry_run"]:
        lines.insert(0, "dry run: nothing was changed")
    if res["forced"]:
        lines.append("forced: added although the linter reported errors")
    for f in res["findings"]:
        lines.append("line %d [%s] %s: %s" % (f["line"], f["rule"], f["severity"], f["message"]))
    if res["note"]:
        lines.append(res["note"])
    lines.append("next step: %s" % res["next_step"])
    _out(args, res, "\n".join(lines))
    return EXIT_OK


def cmd_switch(args, ws):
    from . import ops
    res = ops.cmd_switch(ws, _db(args, ws), args.id, args.state == "on", dry_run=args.dry_run)
    state = "on" if res["enabled"] else "off"
    if res["dry_run"]:
        text = "dry run: nothing was changed; script %d '%s' would be switched %s" % (
            res["id"], res["name"], state)
    else:
        text = "script %d '%s' is now %s\nnext step: %s" % (res["id"], res["name"], state, res["next_step"])
    _out(args, res, text)
    return EXIT_OK


def cmd_restore(args, ws):
    from . import ops
    _out(args, ops.cmd_restore(ws, _db(args, ws), args.id, dry_run=args.dry_run))
    return EXIT_OK


def cmd_status(args, ws):
    from . import ops
    _out(args, ops.cmd_status(ws, _db(args, ws)))
    return EXIT_OK


def cmd_probe(args, ws):
    from . import probe
    if args.action == "on":
        res = probe.cmd_probe_on(ws, _db(args, ws), level=args.level, minutes=args.minutes,
                                 clipboard=args.clipboard, dry_run=args.dry_run, trace=args.trace)
    elif args.action == "off":
        res = probe.cmd_probe_off(ws, _db(args, ws), dry_run=args.dry_run)
    else:
        if not args.out:
            raise SystemExit("probe make needs --out FILE")
        code = []
        index = ws.scripts_dir / "index.json"
        if index.exists():            # names from the user's own scripts, if they were exported
            for e in json.loads(index.read_text(encoding="utf-8")):
                f = ws.scripts_dir / e["file"]
                if f.exists():
                    code.append(f.read_text(encoding="utf-8"))
        res = probe.cmd_probe_make(ws, KIT / "data", code, args.out, level=args.level,
                                   clipboard=args.clipboard, minutes=args.minutes)
    _out(args, res)
    return EXIT_OK


def cmd_grab(args, ws):
    from . import probe
    _out(args, probe.cmd_grab(ws, source=args.source))
    return EXIT_OK


def cmd_dump(args, ws):
    from . import probe
    dump = probe.latest_dump(ws)
    if dump is None:
        sys.stderr.write("no dump yet: run  python tools/live.py grab\n")
        return EXIT_USAGE
    _out(args, dump, probe.format_dump(dump, cab=args.cab))
    return EXIT_OK


def _snapshot(args, ws, refresh=False):
    """The saved system snapshot; read from the database when there is none (or when refreshing)."""
    from . import inventory
    snap = None if refresh else inventory.load(ws)
    return snap if snap is not None else inventory.take(ws, _db(args, ws), KIT / "data")


def _clip(s, n):
    s = str(s).replace("\r", " ").replace("\n", " ")
    return s if len(s) <= n else s[:n - 3] + "..."


def cmd_system(args, ws):
    from . import inventory
    action, words = args.action, args.words
    if action == "param" and len(words) != 1:
        sys.stderr.write("system param needs exactly one parameter name\n")
        return EXIT_USAGE
    if action == "find" and not words:
        sys.stderr.write("system find needs one or more words\n")
        return EXIT_USAGE
    if action == "summary":
        res = inventory.summary(_snapshot(args, ws, refresh=args.refresh))
        res["file"] = str(inventory.snapshot_path(ws))
        _out(args, res, inventory.format_summary(res))
        return EXIT_OK
    snap = _snapshot(args, ws, refresh=args.refresh)
    if action == "params":
        rows = inventory.list_params(snap, level=args.level, own_only=not args.all, words=words)
        lines = ["%d parameter name(s)%s" % (len(rows), "" if args.all else " that are not in the kit's data")]
        for r in rows:
            lines.append("%-10s %-30s %6d uses %5d owners %-11s [%s]%s" % (
                r["level"], _clip(r["name"], 30), r["uses"], r["owners"], _clip(r.get("type", ""), 11),
                _clip(r.get("top_value", ""), 24),
                "  scripts:" + ",".join(str(i) for i in r["used_in_scripts"][:5]) if r.get("used_in_scripts")
                else ("  kit: " + _clip(r.get("about", ""), 50) if r.get("known") else "")))
        _out(args, {"ok": True, "parameters": rows}, "\n".join(lines))
        return EXIT_OK
    if action == "find":
        rows = inventory.find_names(snap, words)
        lines = ["%d match(es)" % len(rows)]
        for r in rows:
            where = r.get("catalog") or r.get("type") or ""
            lines.append("%-12s %6s  %-40s %s" % (r["kind"], r["id"], _clip(r["name"], 40),
                                                   _clip(("[%s] " % where if where else "") + r["description"], 50)))
        _out(args, {"ok": True, "matches": rows}, "\n".join(lines))
        return EXIT_OK
    try:
        res = inventory.param_detail(ws, _db(args, ws), snap, words[0], KIT / "data", limit=args.limit)
    except LookupError as e:
        sys.stderr.write("%s\n" % e)
        return EXIT_USAGE
    lines = ["%s  (%s)" % (res["name"], "known to the kit" if res["known"] else "not in the kit's data: the user's own, or a program name the kit does not list")]
    if res["about"]:
        lines.append("kit: %s" % _clip(res["about"], 100))
    for lv, r in res["levels"].items():
        lines.append("%-10s %d uses on %d owners, %d distinct values, type %s" % (
            lv, r["uses"], r["owners"], r["values"], r.get("type", "")))
    for lv, vals in res["values"].items():
        lines.append("values on %s (from %d rows read):" % (lv, sum(n for _v, n in vals)))
        for v, n in vals:
            lines.append("  %5d  %s" % (n, _clip(v, 90)))
    for lv in ("cabinet", "part", "operation"):
        rows = [u for u in res["uses"] if u["level"] == lv][:8]
        if rows:
            lines.append("examples on %s:" % lv)
            for u in rows:
                # a cabinet is its own owner: say which catalog it is in instead
                where = u["catalog"] if lv == "cabinet" else u["cabinet"]
                lines.append("  %-30s in %-28s %s" % (_clip(u["owner"], 30), _clip(where, 28),
                                                      _clip(u["value"], 30)))
    if res["used_in_scripts"]:
        lines.append("used in scripts: %s" % ", ".join(str(i) for i in res["used_in_scripts"]))
    _out(args, res, "\n".join(lines))
    return EXIT_OK


# ----------------------------------------------------------------------------- parser

def build_parser():
    common = argparse.ArgumentParser(add_help=False)
    # SUPPRESS: these two may be given before or after the command; without it the command's
    # own default would wipe out a value given before the command
    common.add_argument("--work", metavar="DIR", default=argparse.SUPPRESS,
                        help="working folder (default: per-user app data)")
    common.add_argument("--json", action="store_true", default=argparse.SUPPRESS,
                        help="print the result as JSON")
    ap = argparse.ArgumentParser(
        prog="live.py", parents=[common],
        description="Optional live tool (beta): read the Cabinet Vision system on this machine and "
                    "edit scripts safely (a copy is edited, the original is switched off and kept).",
        epilog="Exit codes: 0 done, 1 refused (a safety rule, a database error, no probe report), "
               "2 usage error. Beta: measured on one Cabinet Vision 2026 system. Try every change "
               "with --dry-run first and back up the database before the first real change.")
    ap.add_argument("--version", action="version", version="cv-ucs-kit " + kit_version())
    sub = ap.add_subparsers(dest="command", metavar="<command>")

    def add(name, fn, help_):
        p = sub.add_parser(name, help=help_, description=help_, parents=[common])
        p.set_defaults(fn=fn)
        return p

    p = add("connect", cmd_connect, "Find the Cabinet Vision database on this machine and remember it.")
    p.add_argument("--server", help=r"SQL Server instance, HOST\INSTANCE (default: search this machine)")
    p.add_argument("--database", default="CVData")

    add("intro", cmd_intro, "What to tell the user before the first piece of work: how working with "
                            "you goes. connect prints it on the first connection.")

    p = add("scripts", cmd_scripts, "Copy the installed scripts into the working folder and list them.")
    p.add_argument("--all", action="store_true", help="include switched-off scripts")

    p = add("review", cmd_review, "Lint the exported scripts and list what could be improved.")
    p.add_argument("--limit", type=int, help="show only the N worst scripts")
    p.add_argument("--refresh", action="store_true", help="read the scripts from the database again first")

    p = add("show", cmd_show, "Print one script with its settings.")
    p.add_argument("id", type=int)

    p = add("fork", cmd_fork, "Copy a script, switch the original off, put the copy in its place.")
    p.add_argument("id", type=int)
    p.add_argument("--name", help="name of the copy (default: original name + ' (kit)')")
    p.add_argument("--dry-run", action="store_true", help="try it and undo it; nothing is changed")

    p = add("write", cmd_write, "Save new code into a copy made by fork (never into an original).")
    p.add_argument("id", type=int)
    p.add_argument("--file", required=True, help="file with the new code, or - for standard input")
    p.add_argument("--force", action="store_true", help="save even if the linter reports errors")
    p.add_argument("--dry-run", action="store_true")

    p = add("add", cmd_add, "Install a new script as a row of the tool's own, last in the list, "
                            "switched off unless --on.")
    p.add_argument("--name", required=True, help="name of the new script (at most 61 characters)")
    p.add_argument("--file", required=True, help="file with the code, or - for standard input")
    p.add_argument("--lang", required=True, choices=["m", "js"],
                   help="m: classic macro language; js: JavaScript")
    p.add_argument("--type", choices=["add", "modify", "delete"], default="modify")
    p.add_argument("--apply-class", choices=["cabinet", "part"],
                   help="(js) what the script applies to; a classic script names its own target")
    p.add_argument("--apply-to", metavar="NAMES",
                   help="(js) names separated by |, for example DOR|DWR (cabinet default: CAB, any cabinet)")
    p.add_argument("--prebuild", action="store_true", help="set the script's PreBuild flag")
    p.add_argument("--on", action="store_true", help="switch it on at once (default: off)")
    p.add_argument("--force", action="store_true", help="add even if the linter reports errors")
    p.add_argument("--dry-run", action="store_true")

    p = add("switch", cmd_switch, "Switch a script that add installed on or off.")
    p.add_argument("id", type=int)
    p.add_argument("state", choices=["on", "off"])
    p.add_argument("--dry-run", action="store_true")

    p = add("restore", cmd_restore, "Switch a copy off and its original back on.")
    p.add_argument("id", type=int, help="id of the copy or of its original")
    p.add_argument("--dry-run", action="store_true")

    add("status", cmd_status, "Show the rows this tool created and prove the originals are unchanged.")

    p = add("probe", cmd_probe, "Install, switch off or write out the job-tree probe script.")
    p.add_argument("action", choices=["on", "off", "make"])
    p.add_argument("--level", choices=["tree", "deep"], default="tree")
    p.add_argument("--minutes", type=int, default=30, help="the probe switches itself off after this long")
    p.add_argument("--clipboard", action="store_true",
                   help="also copy the report to the clipboard (off unless asked: a probe that keeps "
                        "writing the clipboard can crash Cabinet Vision)")
    p.add_argument("--trace", action="store_true",
                   help="(on) also write one line per step to cvk_probe_trace.txt in the temp folder; "
                        "use it when no report appears")
    p.add_argument("--out", help="where to write the probe script (make)")
    p.add_argument("--dry-run", action="store_true")

    p = add("grab", cmd_grab, "Read the probe's report and keep a copy.")
    p.add_argument("--from", dest="source", default="file", metavar="file|clipboard|PATH|-")

    p = add("dump", cmd_dump, "Print the latest grabbed job-tree report.")
    p.add_argument("--cab", help="only this cabinet (number or object id)")
    from .inventory import PARAM_LEVELS
    p = add("system", cmd_system, "Read-only inventory of catalogs, parameter names and cabinet, material, "
                                  "schedule, construction and connection names.")
    p.add_argument("action", nargs="?", default="summary", choices=["summary", "params", "param", "find"],
                   help="summary (default), params [words], param NAME, find WORDS")
    p.add_argument("words", nargs="*", help="words to search for, or the parameter name (param)")
    p.add_argument("--refresh", action="store_true", help="read the database again instead of the saved snapshot")
    p.add_argument("--level", choices=PARAM_LEVELS, help="(params) only parameters stored on this level")
    p.add_argument("--all", action="store_true", help="(params) include names the kit already knows")
    p.add_argument("--limit", type=int, default=200, help="(param) at most N rows per level (default 200)")
    return ap


def main(argv):
    _force_utf8()
    ap = build_parser()
    args = ap.parse_args(argv)
    args.json = getattr(args, "json", False)
    args.work = getattr(args, "work", None)
    if not getattr(args, "fn", None):
        ap.print_help()
        return EXIT_USAGE
    ws = Workspace(args.work)
    try:
        return args.fn(args, ws)
    except Exception as e:      # safety refusals and database errors are answers, not crashes
        name = type(e).__name__
        if name in ("Refused", "DbError", "ProbeError"):
            if args.json:
                print(json.dumps({"ok": False, "error": name, "message": str(e)}, ensure_ascii=False))
            else:
                label = {"Refused": "refused", "DbError": "database error"}.get(name, "refused")
                sys.stderr.write("%s: %s\n" % (label, e))
            return EXIT_REFUSED
        raise
