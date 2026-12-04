"""Inventory of the system beyond scripts: catalogs, parameter names and the names of cabinets,
materials, schedules, constructions and connections, as the Cabinet Vision database holds them.

`take` reads everything once (read-only) and saves it as <working folder>/system/system.json;
every other function works on that saved snapshot, so the agent can look things up many times
without touching the database. The main use: tell which parameter names the kit does not know
(the user's own, and program names missing from the kit's lists), where they are stored (cabinet, part, operation, material,
schedule, construction) and with what values.

Snapshot format (version 1):
  {"version": 1, "taken": stamp, "server": str, "database": str,
   "unavailable": {kind: "first line of the error"},
   <kind>: [rows as returned by Database.system_rows]  for every kind in SNAPSHOT_KINDS}
Each row of the six *_params lists also carries: "type" (name of type_id), "known" (the name is
a name or alias in the kit's data), "about" (the kit's description, known names only) and
"used_in_scripts" (ids of exported scripts that use the name as a whole word, own names only).
"""
import json
import re
from collections import Counter
from pathlib import Path

from . import workspace as _workspace

SNAPSHOT_KINDS = ("counts", "param_types", "catalogs", "cabinet_params", "part_params", "operation_params",
                  "material_params", "schedule_params", "construction_params", "material_types",
                  "cabinets", "materials", "schedules", "constructions", "connections")
PARAM_LEVELS = ("cabinet", "part", "operation", "material", "schedule", "construction")
VERSION = 1
RE_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_RE_TOKEN = re.compile(r"[A-Za-z0-9_]+")
_FIND_KINDS = (("cabinets", "cabinet"), ("materials", "material"), ("schedules", "schedule"),
               ("constructions", "construction"), ("connections", "connection"), ("catalogs", "catalog"))


def snapshot_path(ws):
    return Path(ws.root) / "system" / "system.json"


def load(ws):
    """The saved snapshot, or None."""
    snap = ws.load_json(snapshot_path(ws), None)
    return snap if isinstance(snap, dict) else None


# ----------------------------------------------------------------------------- the kit's own names

def kit_names(kit_data_dir):
    """{UPPERCASE name or alias: description} from the kit's system and material parameter lists."""
    out = {}
    for fname in ("system_parameters.json", "material_parameters.json"):
        try:
            with open(Path(kit_data_dir) / fname, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            continue
        for item in data.get("items", []):
            desc = item.get("description") or ""
            for n in [item.get("name", "")] + list(item.get("aliases") or []):
                if n:
                    out.setdefault(n.upper(), desc)
    return out


# ----------------------------------------------------------------------------- scripts that use a name

def _script_tokens(ws):
    """[(script id, upper-case code, set of upper-case word tokens)] for the exported scripts."""
    index = ws.load_json(Path(ws.scripts_dir) / "index.json", None)
    res = []
    if not isinstance(index, list):
        return res
    for e in index:
        try:
            code = (Path(ws.scripts_dir) / e["file"]).read_text(encoding="utf-8-sig").upper()
        except (OSError, KeyError, UnicodeDecodeError):
            continue
        res.append((e.get("id"), code, set(_RE_TOKEN.findall(code))))
    return res


def _used_in(scripts, name):
    """Ids of the scripts whose code contains `name` as a whole word (case-insensitive)."""
    up = name.upper()
    if RE_IDENT.match(name):
        return [sid for sid, _code, toks in scripts if up in toks]
    pat = re.compile(r"(?<![A-Za-z0-9_])" + re.escape(up) + r"(?![A-Za-z0-9_])")
    return [sid for sid, code, _toks in scripts if pat.search(code)]


# ----------------------------------------------------------------------------- take

def take(ws, db, kit_data_dir):
    """Read every snapshot kind, classify the parameter names, save and return the snapshot."""
    snap = {"version": VERSION, "taken": _workspace.utc_stamp(), "server": db.server,
            "database": db.database, "unavailable": {}}
    for kind in SNAPSHOT_KINDS:
        try:
            snap[kind] = db.system_rows(kind)
        except Exception as e:
            if type(e).__name__ != "DbError":
                raise
            text = str(e).strip()
            snap["unavailable"][kind] = (text.splitlines()[0][:200] if text else "database error")
            snap[kind] = []
    known = kit_names(kit_data_dir)
    scripts = _script_tokens(ws)
    types = {r["id"]: r["name"] for r in snap["param_types"]}
    for level in PARAM_LEVELS:
        for row in snap[level + "_params"]:
            row["type"] = types.get(row.get("type_id"), "")
            up = row["name"].upper()
            row["known"] = up in known
            if row["known"]:
                row["about"] = known[up][:120]
            else:
                row["used_in_scripts"] = _used_in(scripts, row["name"])
    ws.save_json(snapshot_path(ws), snap)
    return snap


# ----------------------------------------------------------------------------- summary

def summary(snap):
    """The result of `system`: counts, catalogs, and per level how many names the kit does not know."""
    params, own = {}, {}
    for level in PARAM_LEVELS:
        rows = snap.get(level + "_params", [])
        n_known = sum(1 for r in rows if r.get("known"))
        params[level] = {"names": len(rows), "known": n_known, "own": len(rows) - n_known}
        mine = [r for r in rows if not r.get("known")]
        mine.sort(key=lambda r: (-r.get("uses", 0), r.get("name", "")))
        own[level] = [{"name": r["name"], "uses": r.get("uses", 0), "owners": r.get("owners", 0),
                       "type": r.get("type", ""), "top_value": r.get("top_value", ""),
                       "used_in_scripts": r.get("used_in_scripts", [])} for r in mine[:25]]
    return {
        "ok": True, "taken": snap.get("taken"), "server": snap.get("server"), "database": snap.get("database"),
        "counts": {r["table"]: r["rows"] for r in snap.get("counts", [])},
        "catalogs": snap.get("catalogs", []), "material_types": snap.get("material_types", []),
        "parameters": params, "own_parameters": own, "unavailable": snap.get("unavailable", {}),
        "file": "",
        "next": ["system params [words] [--level L] [--all]: parameter names the kit does not know",
                 "system param NAME: what the kit knows, where it is stored, its values",
                 "system find WORDS...: search cabinet, material, schedule, construction, connection "
                 "and catalog names",
                 "system --refresh: read the database again"],
    }


def _clip(s, n):
    s = str(s).replace("\r", " ").replace("\n", " ")
    return s if len(s) <= n else s[:n - 3] + "..."


def format_summary(result):
    """Plain text for `system`: short lines, nothing wider than about 110 characters."""
    L = ["System inventory taken %s from %s / %s" % (result.get("taken"), result.get("server"),
                                                     result.get("database"))]
    if result.get("file"):
        L.append("saved in %s" % result["file"])
    L += ["", "Rows per table:"]
    for t, n in result.get("counts", {}).items():
        L.append("  %-34s %7d" % (t, n))
    cats = result.get("catalogs", [])
    L += ["", "Catalogs (%d):" % len(cats)]
    for c in cats:
        L.append("  %3d  %-50s %5d cabinets" % (c["id"], _clip(c["name"], 50), c["cabinets"]))
    mt = result.get("material_types", [])
    if mt:
        L += ["", "Materials by type:"]
        for m in mt:
            L.append("  %-30s %5d" % (_clip(m["type"] or "(none)", 30), m["materials"]))
    L += ["", "Parameter names (own = not in the kit's data files: the user's own, or a program",
          "name the kit does not list; \"scripts:\" = ids of the user's scripts that use the name):"]
    L.append("  %-14s %7s %7s %7s" % ("stored on", "names", "known", "own"))
    for level in PARAM_LEVELS:
        p = result.get("parameters", {}).get(level)
        if p:
            L.append("  %-14s %7d %7d %7d" % (level, p["names"], p["known"], p["own"]))
    for level in PARAM_LEVELS:
        rows = result.get("own_parameters", {}).get(level) or []
        if not rows:
            continue
        L += ["", "Not in the kit, stored on %s (most used first, top value in brackets):" % level]
        for r in rows:
            scripts = (" scripts:%s" % ",".join(str(i) for i in r["used_in_scripts"][:5])
                       if r.get("used_in_scripts") else "")
            L.append("  %-30s %6d uses %5d owners %-11s [%s]%s" % (
                _clip(r["name"], 30), r["uses"], r["owners"], _clip(r.get("type", ""), 11),
                _clip(r.get("top_value", ""), 24), scripts))
    if result.get("unavailable"):
        L += ["", "Not readable on this system:"]
        for k, v in result["unavailable"].items():
            L.append("  %s: %s" % (k, _clip(v, 90)))
    L += ["", "Next:"] + ["  " + h for h in result.get("next", [])]
    return "\n".join(L)


# ----------------------------------------------------------------------------- lookups

def list_params(snap, level=None, own_only=True, words=()):
    """Parameter rows (with "level" added); own_only drops names the kit knows; every word must
    appear (case-insensitive) in the name."""
    ws_ = [w.lower() for w in words or ()]
    out = []
    for lv in PARAM_LEVELS:
        if level and lv != level:
            continue
        for r in snap.get(lv + "_params", []):
            if own_only and r.get("known"):
                continue
            low = r.get("name", "").lower()
            if all(w in low for w in ws_):
                row = dict(r)
                row["level"] = lv
                out.append(row)
    return out


def find_names(snap, words):
    """Cabinets, materials, schedules, constructions, connections and catalogs whose name or
    description holds every word (case-insensitive)."""
    ws_ = [w.lower() for w in words or ()]
    catalogs = {c["id"]: c["name"] for c in snap.get("catalogs", [])}
    out = []
    for key, kind in _FIND_KINDS:
        for r in snap.get(key, []):
            text = ("%s %s" % (r.get("name", ""), r.get("description", "") or "")).lower()
            if not all(w in text for w in ws_):
                continue
            row = {"kind": kind, "id": r.get("id"), "name": r.get("name", ""),
                   "description": r.get("description", "") or ""}
            if kind == "cabinet":
                row["catalog_id"] = r.get("catalog_id")
                row["catalog"] = catalogs.get(r.get("catalog_id"), "")
            elif kind == "material":
                row["type"] = r.get("type", "")
            elif kind == "catalog":
                row["cabinets"] = r.get("cabinets", 0)
            out.append(row)
    return out


def param_detail(ws, db, snap, name, kit_data_dir, limit=200):
    """What is known about one parameter name: the kit's description, the snapshot row per level,
    where it is stored (read from the database now) and its commonest values."""
    up = name.upper()
    kit = kit_names(kit_data_dir)
    levels = {}
    for lv in PARAM_LEVELS:
        for r in snap.get(lv + "_params", []):
            if r.get("name", "").upper() == up:
                levels[lv] = r
                break
    uses = db.system_rows("param_uses", name=name, limit=limit)
    if not levels and not uses and up not in kit:
        raise LookupError("no parameter named %s" % name)
    counts = {}
    for u in uses:
        counts.setdefault(u["level"], Counter())[u["value"]] += 1
    values = {lv: [[v, n] for v, n in c.most_common(10)] for lv, c in counts.items()}
    return {"ok": True, "name": name, "known": up in kit, "about": kit.get(up), "levels": levels,
            "uses": uses, "values": values, "used_in_scripts": _used_in(_script_tokens(ws), name)}


def probe_names(ws):
    """Identifiers among the parameter names of the saved snapshot (for the probe); [] without one."""
    snap = load(ws)
    if not snap:
        return []
    names = set()
    for lv in PARAM_LEVELS:
        for r in snap.get(lv + "_params", []):
            n = r.get("name", "")
            if RE_IDENT.match(n) and len(n) <= 64:
                names.add(n)
    return sorted(names)
