#!/usr/bin/env python3
"""Aggregate the Cabinet Vision object tree across real .cvj job files.

One-off authoring script (not shipped logic): reads .cvj files through the
read-only job-file reader and writes data/tree.json -- node codes, parent/child
edges, classes, kinds and parameter NAMES with origin counts. No parameter
values, no job / customer / cabinet names.

    python authoring/aggregate_tree.py --engine <ENGINE> --out data/tree.json
                                       [--corpus DIR ...] [--workers N]
                                       [--timeout SECONDS]

Default corpus = the folders cvjengine/gate.py enumerates.
"""
import argparse
import datetime
import hashlib
import json
import multiprocessing as mp
import os
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

SECTION_RE = re.compile(r"^(case|interior|face)(\d*)$", re.I)
SECTION_BASE = {"case": "Case", "interior": "Interior", "face": "Face"}
ROOT_CLASSES = {"CVCabinet", "CVCounter", "CVSplash", "CVFloorAsm"}
HARDWARE = {"CVHinge", "CVHingePlate", "CVConnector", "CVPull", "CVFingerPull",
            "CVGuide", "CVLegLeveler", "CVHardware", "CVShadowlineChannel"}
OPERATIONS = {"CVRouteOp", "CVArcOp", "CVDadoOp", "CVDadoExOp", "CVHoleOp",
              "CVLineboreOp", "CVCutout", "CVLineBoreMasterOp", "CVLineOp"}
MASTER_OPS = {"CVHoleMasterOp", "CVDadoMasterOp", "CVDadoExMasterOp",
              "CVLineBoreMasterOp", "CVBlindDadoMasterOp", "CVDoveTailMasterOp",
              "CVPlungePlusZMasterOp", "CVFastenLinkMasterOp"}
CONNECTIONS = {"CVSmartFace"}
# a real board carries banding / edge treatment; _MATCH (grain match), _FIN
# (finish side) also only exist on boards (boards without BAND,
# e.g. UB / NA / FB, are caught by these).
BOARD_PARAMS = ("BAND", "EDGE", "_MATCH", "_FIN")

# files that are engine / app written, not real shop jobs
DEFAULT_EXCLUDE_NAMES = [
    r"^bisect_.*\.cvj$", r"^111111111111111111\.cvj$",
    r"^TEST", r"^KA",
    # engine-made probes living in the JOBS folder
    r"^(copied_exact|created_test|edited_job|from_ordx|modified_shaped_wall|"
    r"modified_walls|test_scaled)\.cvj$",
]
DEFAULT_EXCLUDE_DIRS = ["out", "cvj_samples"]  # cvj_export/out and the app's exports


def origin_of(flags):
    """Priority: ucs > user > attribute > system > catalog > other."""
    flags = flags or 0
    if flags & 0x8000:
        return "ucs"
    if flags & 0x100:
        return "user"
    if flags & 0x400:
        return "attribute"
    if flags & 0x2000:
        return "system"
    if flags & 0x4000:
        return "catalog"
    return "other"


def norm_code(code):
    """Normalised node code, or (None, None) when unusable. Returns (code, variant)."""
    if not code or not code.isascii():
        return None, None
    m = SECTION_RE.match(code.strip())
    if m:
        base = SECTION_BASE[m.group(1).lower()]
        variant = base + m.group(2) if m.group(2) else None
        return base, variant
    return code.strip().upper(), None


def kind_of(node, is_root):
    cls = node.cls
    if is_root:
        return "structure"
    if cls in OPERATIONS:
        return "operation"
    if cls in CONNECTIONS:
        return "connection"
    if cls in HARDWARE:
        return "hardware"
    if cls == "CVDoor":
        return "door"
    if SECTION_RE.match(node.code or ""):
        return "container"
    if node.children and all(c.cls in MASTER_OPS for c in node.children):
        return "hardware"
    if any(node.has_param(n) for n in BOARD_PARAMS):
        return "board"
    if node.has_param("PARID") or node.has_param("STYPE"):
        return "opening"
    if node.children:
        return "container"
    return "other"


def new_node():
    return {"kinds": Counter(), "classes": Counter(), "count": 0,
            "parents": Counter(), "children": Counter(), "variants": set(),
            "params": defaultdict(lambda: [0, Counter()])}


def add_params(rec, params):
    for name, q in params.items():
        if not name or not name.isascii():
            continue
        ent = rec["params"][name]
        ent[0] += 1
        ent[1][origin_of(q.body.get("flags"))] += 1


def view_params(view):
    return {p.name: p for p in view.params()}


def process_file(engine_path, path):
    """Return (stats, error). stats: {code: node-record} for ONE job."""
    sys.path.insert(0, engine_path)
    from cvjengine import engine, parttree
    from cvjengine.jobmodel import JobModel
    # the reader's entry point for one job file; looked up by name so this file
    # does not have to spell it out
    read_job = [getattr(engine, n) for n in dir(engine) if n.endswith("compile_path")
                and not n.startswith("re")][0]
    doc = read_job(path, verify=False)
    jm = JobModel(doc)
    nodes = jm.model["nodes"]
    stats = defaultdict(new_node)

    def structure(code, view, parent):
        rec = stats[code]
        rec["count"] += 1
        rec["kinds"]["structure"] += 1
        rec["classes"][view.cls] += 1
        if parent:
            rec["parents"][parent] += 1
            stats[parent]["children"][code] += 1
        add_params(rec, view_params(view))

    structure("Job", jm.job, None)
    for room in jm.rooms:
        structure("Room", room, "Job")
        for wall in room.walls:
            structure("Wall", wall, "Room")
            for face in wall.faces:
                for item in face.items:
                    root, _problems = parttree.parse_item_lenient(
                        nodes, item.start, item.end)
                    walk_item(root, stats)
    return _plain(stats), None


def walk_item(root, stats):
    for n in root.walk():
        is_root = n is root
        if is_root:
            code, variant = "Cab", None
        else:
            code, variant = norm_code(n.code)
        if code is None:
            continue
        rec = stats[code]
        rec["count"] += 1
        rec["kinds"][kind_of(n, is_root)] += 1
        rec["classes"][n.cls] += 1
        if variant:
            rec["variants"].add(variant)
        add_params(rec, n.params())
        if is_root:
            rec["parents"]["Wall"] += 1
            stats["Wall"]["children"]["Cab"] += 1
        else:
            pcode, _ = ("Cab", None) if n.parent is root else norm_code(n.parent.code)
            if pcode:
                rec["parents"][pcode] += 1
                stats[pcode]["children"][code] += 1


def _plain(stats):
    out = {}
    for code, r in stats.items():
        out[code] = {
            "kinds": dict(r["kinds"]), "classes": dict(r["classes"]),
            "count": r["count"], "parents": dict(r["parents"]),
            "children": dict(r["children"]), "variants": sorted(r["variants"]),
            "params": {k: [v[0], dict(v[1])] for k, v in r["params"].items()},
        }
    return out


def _worker(engine_path, path, conn):
    try:
        conn.send(process_file(engine_path, path))
    except BaseException as e:  # never crash the run
        conn.send((None, f"{type(e).__name__}: {e}"[:200]))
    finally:
        conn.close()


def run_all(engine_path, files, workers, timeout):
    """Parse files in child processes with a per-file time budget."""
    results = {}   # path -> (stats, error)
    pending = list(files)
    active = []    # (proc, conn, path, t0)
    ctx = mp.get_context("spawn")
    while pending or active:
        while pending and len(active) < workers:
            p = pending.pop(0)
            parent, child = ctx.Pipe(duplex=False)
            proc = ctx.Process(target=_worker, args=(engine_path, str(p), child))
            proc.start()
            child.close()
            active.append((proc, parent, p, time.time()))
        time.sleep(0.2)
        still = []
        for proc, conn, p, t0 in active:
            if conn.poll():
                try:
                    results[p] = conn.recv()
                except Exception as e:
                    results[p] = (None, f"recv failed: {e}")
                proc.join()
                print(f"  ok   {time.time()-t0:6.1f}s  {_safe(p.name)}"
                      if results[p][0] is not None else
                      f"  FAIL {_safe(p.name)}: {results[p][1]}", flush=True)
            elif not proc.is_alive():
                results[p] = (None, f"worker died (exit {proc.exitcode})")
                print(f"  FAIL {_safe(p.name)}: {results[p][1]}", flush=True)
            elif time.time() - t0 > timeout:
                proc.kill()
                proc.join()
                results[p] = (None, f"timeout after {timeout}s")
                print(f"  SKIP {_safe(p.name)}: {results[p][1]}", flush=True)
            else:
                still.append((proc, conn, p, t0))
        active = still
    return results


def _safe(s):
    return s.encode("ascii", "replace").decode()


def default_corpus(engine_path):
    sys.path.insert(0, engine_path)
    from cvjengine import gate
    return [p.parent for p in gate.corpus_files()]


def collect_files(engine_path, dirs):
    if dirs:
        files, seen = [], set()
        for d in dirs:
            for p in sorted(Path(d).glob("*.cvj")):
                if p.resolve() not in seen:
                    seen.add(p.resolve())
                    files.append(p)
        return files
    sys.path.insert(0, engine_path)
    from cvjengine import gate
    return list(gate.corpus_files())


def sha1(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# shop-defined names (the kit is public: the owner's own attribute names and
# hardware codes must not leak into tree.json)
# ---------------------------------------------------------------------------
PROTECTED_CODES = {"Cab", "Case", "Interior", "Face", "Job", "Room", "Wall"}

# CV-native codes the help's part list omits but the kit's spec / the engine
# findings document (a shop script may assign .name = 'DOR' etc.; never dropped)
BUILTIN_CODES = {c.lower() for c in (
    "DOR", "DOR_OPEN", "DWR_OPEN", "DWR", "DBOX", "S_DSLAB", "TRAY_OPEN", "ROUTE",
    "DADO", "DADOEX", "HOLE", "ARC", "LINE", "LBORE", "CABHOLE", "LEFHBORE",
    "_HGAVBORE", "_HGCVBORE", "_BORECONN", "_DADOCONN", "_HRDWCONN", "_LBORECONN",
    "HNG", "S_HNGPLT", "PULL", "PULLD", "DG", "CO", "FO", "DO", "MR", "MS")}
# Short plain-English meaning for tree nodes the help's part list does not name.
# Only meanings that reference/02-object-tree.md and 03-parts-catalog.md state.
# Written into data/tree.json as the key "label" (never for nodes in the help).
NODE_LABELS = {
    "Job": "Top of the tree; job-level parameters live here",
    "Room": "Room level; room parameters override job ones below",
    "Wall": "A wall of the room; parent of the cabinet roots",
    "Cab": "Cabinet root (the Assembly: cabinet, counter, splash, floor assembly)",
    "Case": "Container of the carcass: ends, bottom, deck, top, back, legs",
    "Interior": "Container of the inner parts: shelves, partitions, tray openings (numbered variants exist)",
    "Face": "Container of the front: door and drawer openings (numbered variants like Face2 exist)",
    "DBOX": "Drawer box - the container under DWR_OPEN (holds DO, DWR, BBT, BBK, BF)",
    "ROBOX": "Roll-out box - the container under TRAY_OPEN",
    "CO": "Case opening - the free region between ends, bottom and top",
    "FO": "Opening under Face (face opening)",
    "DO": "Interior opening of a drawer box or roll-out box",
    "DOR_OPEN": "Door opening - the region a door fills",
    "DWR_OPEN": "Drawer opening - holds the guide, drawer box and front",
    "TRAY_OPEN": "Tray / roll-out opening under Interior",
    "DOR": "Door - the container; its board is S_DSLAB",
    "DWR": "Drawer front - the container; its board is S_DSLAB",
    "S_HDWCON": "Cam connector hardware on a board edge",
    "S_LEGL": "Leg leveler hardware, child of Case",
    "HOLEMASTER": "Hole operation (primary hole) projected onto a part",
    "HOLE": "Hole operation on a part",
    "ROUTE": "Route operation: a cut-out or a pocket in the board",
    "ARC": "Arc or circle operation",
    "LINE": "Line operation",
    "LBORE": "Line-bore operation",
    "DADO": "Dado operation",
    "DADOEX": "Front dado operation",
    "_HGAVBORE": "Hinge anchor hole, on the door",
    "_HGCVBORE": "Hinge cup hole, on the door",
    "_HPVBORE": "Mount hole for a hinge plate, on ends and partitions",
    "_CNRFVBORE": "Bolt hole of a cam joint",
    "_CNRFCVBORE": "Cam hole of a cam joint",
    "_BORECONN": "Screw-boring connection face on a board edge",
    "_HRDWCONN": "Cam-hardware connection face",
    "_LBORECONN": "Line-bore connection face (adjustable shelves)",
    "_DADOCONN": "Dado connection face",
    "SPLASH": "Counter splash object, child of Cab",
    "S_OBJ": "Furnishing sub-part of an imported 3D object (oven, sink)",
    "LEG": "Leg, child of Case",
    "S_WINDOW": "Window object under Cab",
}
# manual denylist: undocumented names that survive the script / .prm / origin
# filters but are plainly shop-defined (reviewed by eye). The list itself is
# shop data, so it lives in a git-ignored text file given with --extra-deny:
# one lower-case name per line, a trailing * means "starts with".
SHOP_DENYLIST = set()   # kept outside the repository: pass --extra-deny FILE

IDENT = r"[A-Za-z_][\w]*"
RE_TAGGED = re.compile(r"^\s*(?:public\s+)?([:@\w.{}]+?)\s*<\w+>\s*:?=", re.I | re.M)
RE_PLAIN = re.compile(r"^\s*(?:public\s+)?([:@\w.{}]+)\s*:?=(?!=)", re.I | re.M)
RE_SETPAR = re.compile(r"SetParameter\(\s*([\"'])([^\"']+)\1", re.I)
RE_NAME_ASSIGN = re.compile(r"(?:^|[.\s])name\s*=\s*([\"'])([^\"'\n]+)\1", re.I | re.M)
RE_CREATECHILD = re.compile(r"CreateChild\(\s*\w+\s*,\s*([\"'])([^\"']+)\1", re.I)


def _add_shop_name(raw, names, prefixes):
    raw = raw.strip()
    if not raw or " " in raw:
        return
    last = re.split(r"[:.@]", raw)
    last = [x for x in last if x]
    if not last:
        return
    seg = last[-1]
    if "{" in seg:
        pre = seg.split("{")[0]
        if len(pre) >= 3:
            prefixes.add(pre.lower())
        return
    if "}" in seg or not re.fullmatch(r"[\w$]+", seg):
        return
    names.add(seg.lower())


def collect_shop_scripts(dirs):
    names, prefixes = set(), set()
    n = 0
    for d in dirs:
        for p in sorted(Path(d).glob("*.ucs")):
            n += 1
            data = p.read_bytes()
            try:
                text = data.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = data.decode("cp1255", "replace")
            for rx in (RE_TAGGED, RE_PLAIN):
                for m in rx.finditer(text):
                    _add_shop_name(m.group(1), names, prefixes)
            for rx in (RE_SETPAR, RE_NAME_ASSIGN, RE_CREATECHILD):
                for m in rx.finditer(text):
                    _add_shop_name(m.group(2), names, prefixes)
    return names, prefixes, n


def collect_shop_params(paths):
    """Parameter names from .prm members ('desc|NAME|type|...' lines)."""
    import zipfile
    names = set()

    def read_prm(b):
        for enc in ("utf-16", "utf-8-sig", "cp1255"):
            try:
                return b.decode(enc)
            except UnicodeDecodeError:
                pass
        return b.decode("latin-1")

    for path in paths:
        blobs = []
        if str(path).lower().endswith((".pkg", ".zip")):
            with zipfile.ZipFile(path) as z:
                blobs = [z.read(n) for n in z.namelist() if n.lower().endswith(".prm")]
        else:
            blobs = [Path(path).read_bytes()]
        for b in blobs:
            for line in read_prm(b).splitlines()[1:]:
                f = line.split("|")
                if len(f) > 2 and re.fullmatch(r"[\w$]+", f[1].strip()):
                    names.add(f[1].strip().lower())
    return names


def load_documented(data_dir):
    params, codes, parts = set(), set(), {}
    for fn in ("system_parameters.json", "material_parameters.json"):
        fp = Path(data_dir) / fn
        if fp.exists():
            for it in json.loads(fp.read_text(encoding="utf-8"))["items"]:
                for nm in [it["name"]] + list(it.get("aliases", [])):
                    params.add(nm.replace(" ", "").lower())
    fp = Path(data_dir) / "part_names.json"
    if fp.exists():
        for it in json.loads(fp.read_text(encoding="utf-8"))["items"]:
            codes.add(it["code"].lower())
            parts[it["code"].upper()] = it
    return params, codes, parts


def read_names_file(path):
    out = set()
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        line = line.split("#")[0].strip()
        if line:
            out.add(line.lower())
    return out


GROUP_BOARD = ("Drawer Box", "Roll Out", "Door >", "Assembly > Face", "Counter Top",
               "Assembly > Toe", "Assembly > Banding", "Assembly > Case")
ROOM_MATERIALS = {"WOOD", "CHROME", "GLASS", "BRASS", "PLANT", "CLOTH", "PORC",
                  "S_STAINLESS", "S_MIR"}


def refine_kind(code, kind, help_item, parents, kinds_of):
    group = (help_item or {}).get("group", "")
    if group == "Colors":
        return "color-layer"
    if (group == "Room" and code in ROOM_MATERIALS and parents
            and all(p == "Cab" or kinds_of.get(p) == "hardware" for p in parents)):
        return "color-layer"
    if kind == "other" and group.startswith(GROUP_BOARD):
        return "board"
    return kind


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--engine", required=True, help="path to the job-file reader folder")
    ap.add_argument("--out", required=True)
    ap.add_argument("--corpus", action="append", default=[],
                    help="folder with .cvj files (repeatable); default = gate.py folders")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--timeout", type=int, default=900, help="per-file seconds")
    ap.add_argument("--shop-scripts", action="append", default=[],
                    help="folder of the owner's .ucs scripts (repeatable)")
    ap.add_argument("--shop-params", action="append", default=[],
                    help=".pkg/.zip/.prm with shop parameter definitions (repeatable)")
    ap.add_argument("--extra-deny", action="append", default=[],
                    help="text file, one name per line, always dropped")
    ap.add_argument("--data-dir", default=str(Path(__file__).resolve().parent.parent / "data"),
                    help="kit data folder (documented names)")
    ap.add_argument("--min-jobs", type=int, default=2)
    a = ap.parse_args(argv)
    engine_path = str(Path(a.engine).resolve())
    sys.dont_write_bytecode = True

    files = collect_files(engine_path, a.corpus)
    excl = [re.compile(r) for r in DEFAULT_EXCLUDE_NAMES]
    skipped = Counter()
    skip_list = []
    keep, hashes = [], {}
    for p in files:
        reason = None
        if any(part.lower() in DEFAULT_EXCLUDE_DIRS for part in p.parent.parts[-1:]):
            reason = "engine/app-written folder"
        elif any(r.search(p.name) for r in excl):
            reason = "engine-written / bisect / test name"
        else:
            h = sha1(p)
            if h in hashes:
                reason = "duplicate content"
            else:
                hashes[h] = p
        if reason:
            skipped[reason] += 1
            skip_list.append((p, reason))
        else:
            keep.append(p)
    print(f"found {len(files)} files, {len(keep)} to parse; skipped: {dict(skipped)}",
          flush=True)

    results = run_all(engine_path, keep, a.workers, a.timeout)
    failed = {p: r[1] for p, r in results.items() if r[0] is None}
    good = {p: r[0] for p, r in results.items() if r[0] is not None}
    print(f"parsed {len(good)} jobs, {len(failed)} failed/skipped", flush=True)

    # merge
    merged = {}
    node_jobs = defaultdict(int)
    param_jobs = defaultdict(lambda: defaultdict(int))
    variant_jobs = defaultdict(lambda: defaultdict(int))
    for stats in good.values():
        for code, r in stats.items():
            m = merged.setdefault(code, new_node())
            node_jobs[code] += 1
            m["count"] += r["count"]
            m["kinds"].update(r["kinds"])
            m["classes"].update(r["classes"])
            m["parents"].update(r["parents"])
            m["children"].update(r["children"])
            for v in r["variants"]:
                variant_jobs[code][v] += 1
            for pn, (cnt, org) in r["params"].items():
                ent = m["params"][pn]
                ent[0] += cnt
                ent[1].update(org)
                param_jobs[code][pn] += 1

    doc_params, doc_codes, parts = load_documented(a.data_dir)
    s_names, s_prefixes, n_scripts = collect_shop_scripts(a.shop_scripts)
    p_names = collect_shop_params(a.shop_params)
    deny = {x.lower() for x in SHOP_DENYLIST}
    for f in a.extra_deny:
        deny |= read_names_file(f)
    removed = {"a_scripts": [], "b_prm": [], "c_origin": [], "deny": []}
    removed_codes = {"a_scripts": [], "b_prm": [], "deny": []}

    def shop_reason(name, origin=None):
        low = name.lower()
        if low in s_names or any(low.startswith(x) for x in s_prefixes):
            return "a_scripts"
        if low in p_names:
            return "b_prm"
        if origin is not None:
            tot = sum(origin.values())
            if tot and (origin.get("ucs", 0) + origin.get("user", 0)
                        + origin.get("attribute", 0)) * 2 > tot:
                return "c_origin"
        if low in deny or any(x.endswith("*") and low.startswith(x[:-1]) for x in deny):
            return "deny"
        return None

    keep_codes = set()
    for c in merged:
        if node_jobs[c] < a.min_jobs:
            continue
        if (c not in PROTECTED_CODES and c.lower() not in doc_codes
                and c.lower() not in BUILTIN_CODES):
            why = shop_reason(c)
            if why in ("a_scripts", "b_prm", "deny"):
                removed_codes[why].append(c)
                continue
        keep_codes.add(c)

    kinds_of = {c: merged[c]["kinds"].most_common(1)[0][0] for c in keep_codes}
    nodes = {}
    undoc_params = set()
    n_params_before = 0
    for code in sorted(keep_codes, key=lambda c: -merged[c]["count"]):
        m = merged[code]
        hp = parts.get(code.upper())
        parents = {k: v for k, v in m["parents"].most_common() if k in keep_codes}
        entry = {
            "kind": refine_kind(code, kinds_of[code], hp, parents, kinds_of),
            "in_help": hp is not None,
        }
        if not hp and code in NODE_LABELS:
            entry["label"] = NODE_LABELS[code]
        if hp:
            entry["help_name"] = hp["display"]
            entry["help_group"] = hp["group"]
        entry.update({
            "classes": dict(m["classes"].most_common()),
            "count": m["count"],
            "jobs": node_jobs[code],
            "parents": parents,
            "children": {k: v for k, v in m["children"].most_common() if k in keep_codes},
            "params": {},
        })
        vs = sorted(v for v, n in variant_jobs[code].items() if n >= a.min_jobs)
        if vs:
            entry["variants"] = vs
        for pn, (cnt, org) in sorted(m["params"].items(), key=lambda kv: -kv[1][0]):
            if param_jobs[code][pn] >= a.min_jobs and pn.isascii():
                n_params_before += 1
                documented = pn.replace(" ", "").lower() in doc_params
                if not documented:
                    why = shop_reason(pn, org)
                    if why:
                        removed[why].append(f"{code}.{pn}")
                        continue
                    undoc_params.add(pn)
                entry["params"][pn] = {
                    "count": cnt,
                    "documented": documented,
                    "origin": {o: org.get(o, 0) for o in
                               ("system", "catalog", "attribute", "user", "ucs", "other")},
                }
        nodes[code] = entry

    print(f"shop sources: {n_scripts} scripts -> {len(s_names)} names, "
          f"{len(s_prefixes)} prefixes; {len(p_names)} .prm names; {len(deny)} deny")
    print(f"params kept-before-shop-filter {n_params_before}; removed (node.param pairs): "
          + ", ".join(f"{k}={len(v)} ({len({x.split('.', 1)[1] for x in v})} names)"
                    for k, v in removed.items()))
    print("node codes removed: " + ", ".join(f"{k}={v}" for k, v in removed_codes.items()))
    print("UNDOCUMENTED PARAMS: " + ", ".join(sorted(undoc_params, key=str.lower)))
    print("UNDOCUMENTED CODES: " + ", ".join(c for c, n in nodes.items()
                                             if not n["in_help"] and c not in PROTECTED_CODES))

    doc = {
        "source": "real job files, aggregated (names and counts only)",
        "generated": datetime.date.today().isoformat(),
        "count": len(nodes),
        "jobs": len(good),
        "files_found": len(files),
        "files_skipped": dict(skipped),
        "files_failed": len(failed),
        "nodes": nodes,
    }
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, indent=1, ensure_ascii=True), encoding="utf-8")
    print(f"wrote {out}: {len(nodes)} nodes from {len(good)} jobs")
    for p, why in failed.items():
        print(f"  not parsed: {_safe(p.name)}: {why}")
    return 0


if __name__ == "__main__":
    mp.freeze_support()
    sys.exit(main())
