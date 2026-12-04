"""Safe edit operations on the live script table: fork, write, restore, status.

The owner's rule, enforced here in code: copy the script, switch the original off, edit only
the copy, preserve the original always. An original's code is never written by this module;
nothing is deleted; the only things that change on an original are its on/off flag and its
list position (both done inside db.fork_script / db.set_disabled).
"""
import os
import re
import sys

_TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _TOOLS not in sys.path:
    sys.path.insert(0, _TOOLS)

from cvucs.known import Known  # noqa: E402

NEXT_STEP = ("Cabinet Vision keeps scripts in memory. In the User Created Standards screen open any "
             "script and close it again so the list is saved; that makes it load the scripts again. "
             "`status` shows whether it has happened. Then rebuild a cabinet to see the change.")
MAX_LINE = 2000      # measured: the program's script editor breaks lines longer than 2047 characters
SUFFIX = " (kit)"
MAX_NAME = 61
DIVIDER = 4

_KNOWN = []


class Refused(Exception):
    """The safety rules said no; the message says why."""


# ------------------------------------------------------------------ helpers
def _known():
    if not _KNOWN:
        _KNOWN.append(Known.from_data())
    return _KNOWN[0]


def lint_text(code, macro_type):
    """Linter findings (list of dicts) for UCS:M (macro_type 0) or UCS:JS (macro_type 1) text."""
    if int(macro_type or 0) == 1:
        from cvucs import lint_js
        found = lint_js.lint_js(code, _known())
    else:
        from cvucs import lint_m
        found = lint_m.lint_m(code, _known())
    found = sorted(found, key=lambda f: (f.line, f.col))
    out = [{"severity": f.severity, "rule": f.rule, "line": f.line, "col": f.col,
            "message": f.message, "suggestions": list(f.suggestions or [])} for f in found]
    for n, line in enumerate((code or "").splitlines(), 1):
        if len(line) > MAX_LINE:
            out.append({"severity": "error", "rule": "line-too-long", "line": n, "col": MAX_LINE + 1,
                        "message": "line of %d characters: the program's script editor breaks lines "
                                   "longer than 2047 characters, which cuts the code in two. Split it."
                                   % len(line), "suggestions": []})
    return out


def _crlf(code):
    return re.sub(r"\r\n|\r|\n", "\r\n", code or "")


def _now():
    from .workspace import utc_stamp
    return utc_stamp()


def _same(a, b):
    return str(a).upper() == str(b).upper()


def _pick_name(base, taken):
    """base + ' (kit)', whole at most 61 characters (the original part is cut), unique."""
    taken = set(n.lower() for n in taken)
    n = 1
    while True:
        suffix = SUFFIX if n == 1 else " (kit %d)" % n
        name = base[:max(0, MAX_NAME - len(suffix))] + suffix
        if name.lower() not in taken:
            return name
        n += 1


# ------------------------------------------------------------------ baseline
def baseline(ws, db, dry_run=False):
    """Record sha + name of every row not in the ledger, once per id. Returns how many were added."""
    led = ws.ledger()
    mine = set(int(e["id"]) for e in led["created"])
    base = led["baseline"]
    added = 0
    for ucs_id, fp in db.fingerprint().items():
        if int(ucs_id) in mine or str(ucs_id) in base:
            continue
        base[str(ucs_id)] = {"sha": fp["code_sha256"], "name": fp["name"]}
        added += 1
    if added and not dry_run:
        ws.save_ledger(led)
    return added


# ------------------------------------------------------------------ fork
def cmd_fork(ws, db, ucs_id, name=None, dry_run=False):
    ucs_id = int(ucs_id)
    if ws.created(ucs_id) is not None:
        raise Refused("row %d was created by this tool; fork the original it was copied from "
                      "(or write to it directly)." % ucs_id)
    row = db.get_script(ucs_id)
    if row is None:
        raise Refused("no script with id %d in the database." % ucs_id)
    if int(row["type_id"]) == DIVIDER:
        raise Refused("row %d is a Divider; there is no code to copy." % ucs_id)
    for e in ws.ledger()["created"]:
        if e.get("kind") == "copy" and e.get("of") is not None and int(e["of"]) == ucs_id \
                and e.get("status") == "on" and db.get_script(e["id"]) is not None:
            raise Refused("script %d already has a live copy (id %d, '%s'); write to that copy, "
                          "or restore it first." % (ucs_id, int(e["id"]), e.get("name")))
    taken = [r["name"] for r in db.list_scripts()]
    if name:
        new_name = str(name)[:MAX_NAME]
        if new_name.lower() in set(t.lower() for t in taken):
            raise Refused("a script named '%s' already exists." % new_name)
    else:
        new_name = _pick_name(row["name"], taken)
    would_add = baseline(ws, db, dry_run=dry_run)
    backup = None
    if not dry_run:
        backup = str(ws.backup(row, "fork"))
    res = db.fork_script(ucs_id, new_name, dry_run=dry_run)
    if not dry_run:
        ws.add_created({"id": int(res["id"]), "rguid": res["rguid"], "name": new_name,
                        "kind": "copy", "of": ucs_id,
                        "original_disabled": bool(res["original_disabled"]),
                        "created": _now(), "status": "on"})
    return {"ok": True, "dry_run": bool(dry_run), "original_id": ucs_id,
            "original_name": row["name"], "copy_id": int(res["id"]), "copy_name": new_name,
            "copy_rguid": res["rguid"], "ordinal": res["ordinal"],
            "original_disabled": bool(res["original_disabled"]),
            "original_now_disabled": True, "baseline_added": would_add,
            "backup": backup, "next_step": NEXT_STEP}


# ------------------------------------------------------------------ write
def cmd_write(ws, db, ucs_id, code, force=False, dry_run=False):
    ucs_id = int(ucs_id)
    entry = ws.created(ucs_id)
    if entry is None:
        raise Refused("row %d is an original; fork it first (the tool never writes an "
                      "original's code)." % ucs_id)
    row = db.get_script(ucs_id)
    if row is None:
        raise Refused("row %d no longer exists in the database." % ucs_id)
    if not _same(row["rguid"], entry["rguid"]):
        raise Refused("row %d no longer carries the rGUID recorded in the ledger; refusing to "
                      "write." % ucs_id)
    code = _crlf(code)
    findings = lint_text(code, row.get("macro_type"))
    errors = [f for f in findings if f["severity"] == "error"]
    if errors and not force:
        raise Refused("the linter found %d error(s); first: line %d [%s] %s. Fix them, or use "
                      "force to write anyway." % (len(errors), errors[0]["line"],
                                                  errors[0]["rule"], errors[0]["message"]))
    backup = None
    if not dry_run:
        backup = str(ws.backup(row, "write"))
    db.set_code(ucs_id, entry["rguid"], code, dry_run=dry_run)
    # Cabinet Vision's own working copy of this script is now out of date; left in place it
    # makes the program ask the user to "restore the old script", which would undo this write
    from . import drafts
    stale = drafts.set_aside(ws, row["name"], code, dry_run=dry_run)
    return {"ok": True, "dry_run": bool(dry_run), "id": ucs_id, "name": row["name"],
            "chars": len(code), "forced": bool(force and errors), "findings": findings,
            "errors": len(errors), "backup": backup, "working_copies": stale,
            "note": drafts.note(stale), "next_step": NEXT_STEP}


# ------------------------------------------------------------------ restore
def _find_pair(ws, ucs_id):
    led = ws.ledger()["created"]
    for e in led:
        if int(e["id"]) == ucs_id:
            return e
    copies = [e for e in led if e.get("kind") == "copy" and e.get("of") is not None
              and int(e["of"]) == ucs_id]
    if not copies:
        raise Refused("row %d is neither a copy made by this tool nor the original of one." % ucs_id)
    live = [e for e in copies if e.get("status") == "on"]
    return (live or copies)[-1]


def cmd_restore(ws, db, ucs_id, dry_run=False):
    ucs_id = int(ucs_id)
    entry = _find_pair(ws, ucs_id)
    copy_id = int(entry["id"])
    orig_id = int(entry["of"]) if entry.get("of") is not None else None
    notes = []
    copy_present = db.get_script(copy_id) is not None
    if copy_present:
        db.set_disabled(copy_id, True, rguid=entry["rguid"], dry_run=dry_run)
    else:
        notes.append("the copy (id %d) no longer exists in the database." % copy_id)
    original_restored = None
    if orig_id is not None and entry.get("original_disabled") is not None:
        if db.get_script(orig_id) is not None:
            original_restored = bool(entry["original_disabled"])
            db.set_disabled(orig_id, original_restored, dry_run=dry_run)
        else:
            notes.append("the original (id %d) no longer exists in the database." % orig_id)
    if not dry_run:
        ws.update_created(copy_id, status="off")
    return {"ok": True, "dry_run": bool(dry_run), "copy_id": copy_id, "copy_name": entry.get("name"),
            "copy_present": copy_present, "original_id": orig_id,
            "original_disabled": original_restored, "notes": notes, "next_step": NEXT_STEP}


# ------------------------------------------------------------------ status
def cmd_status(ws, db):
    led = ws.ledger()
    live = dict((int(r["id"]), r) for r in db.list_scripts())
    mine = set(int(e["id"]) for e in led["created"])
    # Cabinet Vision saves every row at once when it saves its list, and loads the scripts again
    # at that moment. A row of ours written after that moment is not in its memory yet.
    stamps = {}
    for r in live.values():
        if int(r["id"]) not in mine and r.get("last_update"):
            s = str(r["last_update"])[:19]
            stamps[s] = stamps.get(s, 0) + 1
    saved_at = max(stamps, key=lambda s: (stamps[s], s)) if stamps else None
    rows, waiting = [], []
    for e in led["created"]:
        r = live.get(int(e["id"]))
        pending = bool(r and saved_at and str(r.get("last_update") or "")[:19] > saved_at)
        if pending:
            waiting.append(int(e["id"]))
        rows.append({"id": int(e["id"]), "kind": e.get("kind"), "of": e.get("of"),
                     "waiting_for_reload": pending,
                     "name": r["name"] if r else e.get("name"), "ledger_name": e.get("name"),
                     "status": e.get("status"), "exists": r is not None,
                     "disabled": bool(r["disabled"]) if r else None,
                     "ordinal": r["ordinal"] if r else None,
                     "original_disabled": e.get("original_disabled"), "created": e.get("created")})
    fp = db.fingerprint()
    changed, missing = [], []
    for k, b in led["baseline"].items():
        i = int(k)
        cur = fp.get(i)
        if cur is None:
            missing.append(i)
        elif cur["code_sha256"] != b["sha"]:
            changed.append(i)
    return {"ok": True, "created": rows, "list_saved_at": saved_at, "waiting_for_reload": waiting,
            "baseline_count": len(led["baseline"]),
            "originals_changed": sorted(changed), "originals_missing": sorted(missing),
            "originals_preserved": not changed and not missing}
