"""The probe: a UCS:JS script that reports the real job tree and parameter values.

The probe only reads the job. It does its work only while a switch file exists and has not
expired, and it writes its report to a file in the live tool's working folder.

Report format (version 1), one record per line, fields separated by "|". Inside a field the
backslash is written as two backslashes, the separator as backslash-p and every character
outside printable ASCII as backslash-uXXXX, so a value can hold anything. The 16 core fields
of an object, in this order: objid, object, name, class, type, desc, x, y, z, dx, dy, dz,
ax, ay, az, qty.

    #cvk-dump 1|written=T|armed=T|runs=N|cabinets=N|cut=NOTES
    H|level|core x16                      chain object above a cabinet (1 = face ... job last)
    HP|level|name|flag|value              a parameter of that object
    O|depth|core x16                      overview of the job (cabinets are not entered)
    K|objid|cabno|ms|run|cut              start of a cabinet block (latest block per objid wins)
    T|objid|depth|core x16                the cabinet and every object below it, depth first
    P|objid|name|flag|value               a parameter of the cabinet
    Q|objid|index|name|value              (deep) value of tree object `index` that differs from its parent

flag: 1 = stored on that object, 0 = inherited from higher up, ? = could not tell.
"""
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from . import drafts as _drafts
from . import inventory
from . import workspace as _workspace

PROBE_NAME = "cv-ucs-kit probe"
PROBE_MARK = "// cv-ucs-kit probe"      # first characters of every text this tool puts in the row
PROBE_OFF_CODE = "// cv-ucs-kit probe - switched off. This script does nothing and is safe to delete.\r\n"

CORE_KEYS = ("objid", "object", "name", "class", "type", "desc",
             "x", "y", "z", "dx", "dy", "dz", "ax", "ay", "az", "qty")

HERE = Path(__file__).resolve().parent
TEMPLATE_PATH = HERE / "probe_template.js"
KIT_DATA_DIR = HERE.parent.parent / "data"

RE_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
BOM = chr(0xFEFF)


class ProbeError(Exception):
    pass


# ---------------------------------------------------------------------- names
def _identifier(name):
    """The plain identifier a name expression stands for (last dotted part), or None."""
    name = name.strip()
    if "." in name:
        name = name.rsplit(".", 1)[1]
    name = re.sub(r"@\d+$", "", name)
    return name if RE_IDENT.match(name) else None


_RE_JS_CALL = re.compile(r"""\b(?:SetParameter|GetParameterValue|HasParameter|Evaluate)\s*\(\s*(['"])([^'"\n]+)\1""")
_RE_JS_PROP = re.compile(r"\b_this\.([A-Za-z_]\w*)\s*=(?!=)")
_RE_M_ASSIGN = re.compile(r"^\s*([A-Za-z_][\w.@]*)(?:<\w+>)?\s*=(?!=)", re.M)
_RE_JS_HINT = re.compile(r"\b(?:var|let|const|function)\b|\b_this\b|\bSetParameter\s*\(")


def _names_from_code(code):
    found = set()
    if not code:
        return found
    if _RE_JS_HINT.search(code):
        for m in _RE_JS_CALL.finditer(code):
            n = _identifier(m.group(2))
            if n:
                found.add(n)
        for m in _RE_JS_PROP.finditer(code):
            found.add(m.group(1))
    else:
        text = "\n".join(l for l in code.splitlines() if not l.lstrip().startswith(";"))
        for m in _RE_M_ASSIGN.finditer(text):
            n = _identifier(m.group(1))
            if n:
                found.add(n)
    return found


def collect_names(kit_data_dir, user_code, extra=()):
    """Plain identifiers from the kit's parameter lists plus every name the user's scripts use,
    plus the identifiers among `extra` (for example the parameter names of the system inventory)."""
    names = set()
    for fname in ("system_parameters.json", "material_parameters.json"):
        path = Path(kit_data_dir) / fname
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            continue
        for item in data.get("items", []):
            n = item.get("name", "")
            if RE_IDENT.match(n):
                names.add(n)
    for code in user_code or []:
        names |= _names_from_code(code)
    names |= {n for n in extra or () if isinstance(n, str) and RE_IDENT.match(n)}
    return sorted(n for n in names if len(n) <= 64)


# ---------------------------------------------------------------------- the script
def js_string(s):
    """A JS string literal, pure ASCII: backslash and quote escaped, the rest as \\uXXXX."""
    out = ['"']
    for ch in str(s):
        o = ord(ch)
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif 0x20 <= o < 0x7F:
            out.append(ch)
        elif o > 0xFFFF:
            o -= 0x10000
            out.append("\\u%04x\\u%04x" % (0xD800 + (o >> 10), 0xDC00 + (o & 0x3FF)))
        else:
            out.append("\\u%04x" % o)
    out.append('"')
    return "".join(out)


_CLIP_CALL = "try { _cvSystem.CopyToClipboard(txt); } catch (w4) { }"


TRACE_NAME = "cvk_probe_trace.txt"       # in the user's temp folder, only with trace=True
_TRACE_CODE = ('try { var __cvkTP = String(ExtendedHostFunctions.type("System.IO.Path").GetTempPath()) + "'
               + TRACE_NAME + '"; var __cvkTF = ExtendedHostFunctions.type("System.IO.File"); '
               '__cvkT = function (s) { try { __cvkTF.AppendAllText(__cvkTP, Date.now() + " " + String(s) + '
               '"\\r\\n"); } catch (e) { } }; __cvkT("probe started"); } catch (__cvkE0) { }')


MAX_LINE = 1000      # measured: the program's script editor breaks lines longer than 2047 characters


def _name_lines(names, width=110):
    """The names as short JS string lines: '        "A|B|C",' one per line."""
    lines, cur = [], ""
    for n in names:
        if cur and len(cur) + 1 + len(n) > width:
            lines.append(cur)
            cur = n
        else:
            cur = (cur + "|" + n) if cur else n
    if cur:
        lines.append(cur)
    return "\n".join('        "%s",' % l for l in lines)


def build_probe(names, dump_path, switch_path, level="tree", clipboard=False, expiry_ms=0, trace=False):
    """The UCS:JS text (ASCII, CRLF line ends).

    `clipboard` adds the clipboard call; default none. `expiry_ms` (epoch milliseconds) is
    written into the script: after it the script returns at once, with no file check at all.
    `trace` makes it write one line per step to a trace file, for finding out why no report came.
    """
    if level not in ("tree", "deep"):
        raise ValueError("level must be 'tree' or 'deep'")
    clean = sorted({n for n in names if RE_IDENT.match(n)})
    with open(TEMPLATE_PATH, encoding="ascii") as fh:
        text = fh.read()
    text = (text.replace("@@SWITCH@@", js_string(switch_path))
                .replace("@@DUMP@@", js_string(dump_path))
                .replace("@@DEEP@@", "true" if level == "deep" else "false")
                .replace("@@CLIP@@", _CLIP_CALL if clipboard else "")
                .replace("@@EXPIRY@@", "%d" % int(expiry_ms or 0))
                .replace("@@TRACE@@", _TRACE_CODE if trace else "")
                .replace("@@NAMES@@", _name_lines(clean)))
    longest = max(len(l) for l in text.splitlines())
    if longest > MAX_LINE:
        raise ProbeError("a line of the probe is %d characters long; the limit is %d" % (longest, MAX_LINE))
    text = text.replace("\r\n", "\n").replace("\n", "\r\n")
    text.encode("ascii")   # raises if anything non-ASCII slipped in
    return text


# ---------------------------------------------------------------------- the switch
def expiry_in(minutes):
    return int(time.time() * 1000) + int(minutes * 60000)


def arm(ws, minutes=30, expiry_ms=None):
    """Write the switch file: one line, the expiry as epoch milliseconds."""
    ws.ensure()
    expiry = int(expiry_ms) if expiry_ms else expiry_in(minutes)
    with open(ws.switch_path, "w", encoding="ascii", newline="\n") as fh:
        fh.write("%d\n" % expiry)


def disarm(ws):
    try:
        Path(ws.switch_path).unlink()
    except FileNotFoundError:
        pass


def _armed_until_ms(ws):
    try:
        txt = Path(ws.switch_path).read_text(encoding="ascii", errors="replace")
        return int(re.search(r"\d+", txt).group(0))
    except (OSError, AttributeError, ValueError):
        return None


# ---------------------------------------------------------------------- parsing
_RE_ESC = re.compile(r"\\(\\|p|u[0-9a-fA-F]{4})")


def _unesc(s):
    if "\\" not in s:
        return s

    def rep(m):
        g = m.group(1)
        if g == "\\":
            return "\\"
        if g == "p":
            return "|"
        return chr(int(g[1:], 16))
    out = _RE_ESC.sub(rep, s)
    try:   # join surrogate pairs
        return out.encode("utf-16-le", "surrogatepass").decode("utf-16-le")
    except UnicodeError:
        return out


def _pad(fields, n):
    return fields + [""] * (n - len(fields))


def _core(fields):
    f = _pad(list(fields), len(CORE_KEYS))[:len(CORE_KEYS)]
    return dict(zip(CORE_KEYS, (_unesc(x) for x in f)))


def _int(s, default=0):
    try:
        return int(s)
    except (TypeError, ValueError):
        return default


def _new_cab():
    return {"line": {}, "params": {}, "local": [], "unknown_local": [], "tree": [],
            "deep": {}, "cut": "", "_meta": {}}


def _mark(item, name, flag):
    if flag == "1":
        item["local"].append(name)
    elif flag == "?":
        item["unknown_local"].append(name)


def parse_dump(text):
    """Read a report back. Accepts CRLF or LF, lost trailing spaces, and chat noise around it.

    Returns {"header", "chain", "overview", "cabinets": {objid: {"line", "params", "local",
    "unknown_local", "tree", "deep", "cut"}}, "notes"}. Objects are dicts with the core keys
    (see CORE_KEYS); chain items add level, params, local; overview and tree items add depth;
    a cabinet's "line" is its own object plus cabno, ms, run, cut; "deep" maps a tree index to
    {name: value}.
    """
    dump = {"header": {}, "chain": [], "overview": [], "cabinets": {}, "notes": []}
    chain = {}
    cabs = dump["cabinets"]

    def cab_of(objid):
        if objid not in cabs:
            cabs[objid] = _new_cab()
        return cabs[objid]

    for raw in (text or "").lstrip(BOM).splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#cvk-dump"):
            parts = line.split("|")
            words = parts[0].split()
            hdr = {"version": _int(words[1]) if len(words) > 1 else 0}
            for kv in parts[1:]:
                if "=" in kv:
                    k, v = kv.split("=", 1)
                    hdr[k] = _unesc(v)
            for k in ("runs", "cabinets"):
                if k in hdr:
                    hdr[k] = _int(hdr[k])
            dump["header"] = hdr
            continue
        f = line.split("|")
        tag = f[0]
        if tag == "H":
            f = _pad(f, 2 + len(CORE_KEYS))
            item = {"level": _int(f[1])}
            item.update(_core(f[2:]))
            item.update({"params": {}, "local": [], "unknown_local": []})
            chain[item["level"]] = item
            dump["chain"].append(item)
        elif tag == "HP":
            f = _pad(f, 5)
            item = chain.get(_int(f[1]))
            if item is not None:
                name = _unesc(f[2])
                item["params"][name] = _unesc("|".join(f[4:]))
                _mark(item, name, f[3])
        elif tag == "O":
            f = _pad(f, 2 + len(CORE_KEYS))
            item = {"depth": _int(f[1])}
            item.update(_core(f[2:]))
            dump["overview"].append(item)
        elif tag == "K":
            f = _pad(f, 6)
            objid = _unesc(f[1])
            cab = cabs[objid] = _new_cab()
            cab["_meta"] = {"cabno": _unesc(f[2]), "ms": _int(f[3]), "run": _int(f[4])}
            cab["cut"] = _unesc(f[5])
        elif tag == "T":
            f = _pad(f, 3 + len(CORE_KEYS))
            item = {"depth": _int(f[2])}
            item.update(_core(f[3:]))
            cab_of(_unesc(f[1]))["tree"].append(item)
        elif tag == "P":
            f = _pad(f, 5)
            cab = cab_of(_unesc(f[1]))
            name = _unesc(f[2])
            cab["params"][name] = _unesc("|".join(f[4:]))
            _mark(cab, name, f[3])
        elif tag == "Q":
            f = _pad(f, 5)
            cab = cab_of(_unesc(f[1]))
            cab["deep"].setdefault(_int(f[2]), {})[_unesc(f[3])] = _unesc("|".join(f[4:]))
    # finish: the cabinet's own line = its first tree object plus the block's meta
    for objid, cab in cabs.items():
        meta = cab.pop("_meta", {})
        line = dict(cab["tree"][0]) if cab["tree"] else {"objid": objid}
        line.pop("depth", None)
        line.update(meta)
        line["cut"] = cab["cut"]
        cab["line"] = line
    notes = []
    if dump["header"].get("cut"):
        notes.append(dump["header"]["cut"])
    for objid, cab in cabs.items():
        if cab["cut"]:
            notes.append("cabinet %s: %s" % (objid, cab["cut"]))
    dump["notes"] = notes
    return dump


def dump_counts(dump):
    objects = (len(dump["chain"]) + len(dump["overview"])
               + sum(len(c["tree"]) for c in dump["cabinets"].values()))
    return {"cabinets": len(dump["cabinets"]), "objects": objects}


# ---------------------------------------------------------------------- readable text
def _brief(o):
    bits = [o.get("name") or "?"]
    if o.get("class"):
        bits.append("class " + o["class"])
    if o.get("type"):
        bits.append("type " + o["type"])
    if o.get("desc"):
        bits.append('"%s"' % o["desc"])
    bits.append("at %s,%s,%s" % (o.get("x", ""), o.get("y", ""), o.get("z", "")))
    bits.append("size %s x %s x %s" % (o.get("dx", ""), o.get("dy", ""), o.get("dz", "")))
    bits.append("OBJECT %s OBJID %s" % (o.get("object", ""), o.get("objid", "")))
    return "  ".join(bits)


def _params_text(params, local, indent="    "):
    loc = set(local)
    return ["%s%s%s = %s" % (indent, "*" if n in loc else " ", n, params[n]) for n in sorted(params)]


def format_dump(dump, cab=None):
    """Readable text of a parsed dump; `cab` (a cabinet number or an OBJID) limits it to one cabinet."""
    hdr = dump.get("header", {})
    out = ["cv-ucs-kit dump, written %s, %s run(s), %d cabinet(s)"
           % (hdr.get("written", "?"), hdr.get("runs", "?"), len(dump["cabinets"]))]
    for n in dump.get("notes", []):
        out.append("NOTE: " + n)
    cabs = dump["cabinets"]
    if cab is not None:
        want = str(cab).strip()
        sel = [k for k, c in cabs.items() if k == want or c["line"].get("cabno") == want]
        if not sel:
            known = ", ".join("%s (no. %s)" % (k, c["line"].get("cabno", "")) for k, c in cabs.items())
            out.append("cabinet %s is not in this dump. Known: %s" % (want, known or "none"))
            return "\n".join(out)
    else:
        sel = list(cabs)
        if dump["chain"]:
            out.append("")
            out.append("Chain above the cabinet (1 = nearest). * marks a value stored on that object:")
            for c in dump["chain"]:
                out.append("  [%d] %s" % (c["level"], _brief(c)))
                out.extend(_params_text(c["params"], c["local"]))
        if dump["overview"]:
            out.append("")
            out.append("Job overview (cabinets are listed, not entered):")
            for o in dump["overview"]:
                out.append("  %s%s" % ("  " * o["depth"], _brief(o)))
    for k in sel:
        c = cabs[k]
        ln = c["line"]
        out.append("")
        out.append("Cabinet no. %s (OBJID %s), run %s, %s ms%s"
                   % (ln.get("cabno", ""), k, ln.get("run", ""), ln.get("ms", ""),
                      ", CUT: " + c["cut"] if c["cut"] else ""))
        out.append("  Tree:")
        for o in c["tree"]:
            out.append("  %s%s" % ("  " * o["depth"], _brief(o)))
        out.append("  Parameters (* = stored on the cabinet, others come from higher up):")
        out.extend(_params_text(c["params"], c["local"]))
        if c["deep"]:
            out.append("  Values that differ from the parent object:")
            for idx in sorted(c["deep"]):
                nm = c["tree"][idx]["name"] if idx < len(c["tree"]) else "#%d" % idx
                out.append("    %s (tree object %d):" % (nm, idx))
                for pn in sorted(c["deep"][idx]):
                    out.append("      %s = %s" % (pn, c["deep"][idx][pn]))
    return "\n".join(out)


# ---------------------------------------------------------------------- commands
def _next_steps(minutes):
    return ("Cabinet Vision keeps its scripts in memory, so it must load them again: in the User Created "
            "Standards screen open any script and close it so the list is saved (`status` shows when "
            "that has happened). Then move a cabinet (the probe runs on that cabinet and its "
            "neighbours), or reopen the job to get every cabinet. The probe is armed for %d minutes. "
            "Then run grab to read the report, and run probe off when you are done. No report? Run "
            "probe on --trace and read %s in the temp folder." % (minutes, TRACE_NAME))


def _ledger_probe(ws):
    entries = [e for e in ws.ledger()["created"] if e.get("kind") == "probe"]
    return entries[-1] if entries else None


def _utc_iso(ms):
    if ms is None:
        return None
    return datetime.fromtimestamp(ms / 1000.0, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def adopt_probe(ws, db, dry_run=False):
    """Take back a probe row that an earlier working folder left in the database.

    Only a row with the probe's name AND the kit's own first line is taken; it goes into the
    ledger as a probe that is off. Returns the ledger entry, or None when there is no such row.
    """
    for s in db.list_scripts():
        if s["name"] != PROBE_NAME:
            continue
        known = ws.created(s["id"])
        if known is not None:
            return known                      # already in the ledger: nothing to take back
        row = db.get_script(s["id"])
        if row is None or not (row.get("code") or "").startswith(PROBE_MARK):
            raise ProbeError("a script named '%s' (id %s) exists that this tool did not make; "
                             "rename it in Cabinet Vision first." % (PROBE_NAME, s["id"]))
        entry = {"id": int(row["id"]), "rguid": row["rguid"], "name": PROBE_NAME, "kind": "probe",
                 "of": None, "original_disabled": None, "created": _workspace.utc_stamp(),
                 "status": "off"}
        if not dry_run:
            led = ws.ledger()
            led["created"].append(entry)
            led["baseline"].pop(str(entry["id"]), None)    # it is ours, not an original
            ws.save_ledger(led)
        return entry
    return None


def cmd_probe_on(ws, db, level="tree", minutes=30, clipboard=False, dry_run=False, trace=False):
    expiry = expiry_in(minutes)
    entry = _ledger_probe(ws)
    row = db.get_script(entry["id"]) if entry else None
    if row is None:
        entry = adopt_probe(ws, db, dry_run=dry_run)
        row = db.get_script(entry["id"]) if entry else None
    ledger_ids = {int(e["id"]) for e in ws.ledger()["created"]}
    if entry:
        ledger_ids.add(int(entry["id"]))
    codes = []
    for s in db.list_scripts():
        if s.get("disabled") or int(s["id"]) in ledger_ids:
            continue
        other = db.get_script(s["id"])
        if other and other.get("code"):
            codes.append(other["code"])
    system_names = inventory.probe_names(ws)
    names = collect_names(KIT_DATA_DIR, codes, extra=system_names)
    code = build_probe(names, str(ws.dump_path), str(ws.switch_path), level=level, clipboard=clipboard,
                       expiry_ms=expiry, trace=trace)
    result = {"level": level, "clipboard": bool(clipboard), "trace": bool(trace),
              "names": len(names), "system_names": len(system_names), "chars": len(code),
              "scripts_read": len(codes), "dry_run": bool(dry_run), "minutes": minutes}
    if row is not None:
        rguid = entry["rguid"]
        db.set_code(entry["id"], rguid, code, dry_run=dry_run)
        db.set_disabled(entry["id"], False, rguid=rguid, dry_run=dry_run)
        result.update(action="updated", id=entry["id"], rguid=rguid)
        if not dry_run:
            ws.update_created(entry["id"], status="on")
    else:
        res = db.insert_script({"name": PROBE_NAME, "code": code, "type_id": 2, "macro_type": 1,
                                "apply_type": 1, "apply_condition": "CAB"}, dry_run=dry_run)
        result.update(action="created", id=res["id"], rguid=res["rguid"], ordinal=res.get("ordinal"))
        if not dry_run:
            ws.add_created({"id": res["id"], "rguid": res["rguid"], "name": PROBE_NAME, "kind": "probe",
                            "of": None, "original_disabled": None, "created": _workspace.utc_stamp(),
                            "status": "on"})
    result["working_copies"] = _drafts.set_aside(ws, PROBE_NAME, code, dry_run=dry_run)
    if _workspace.redirect_risk(ws.root):
        result["warning"] = ("the working folder is under AppData. If this tool runs inside a packaged "
                             "app, Cabinet Vision may not see the files written there; use the default "
                             "folder or pass --work with a folder outside AppData.")
    if dry_run:
        result["armed_until"] = None
    else:
        arm(ws, minutes, expiry_ms=expiry)   # last: nothing is armed when a database write failed
        result["armed_until"] = _utc_iso(_armed_until_ms(ws))
    result["next_steps"] = _next_steps(minutes)
    return result


def cmd_probe_off(ws, db, dry_run=False):
    if not dry_run:
        disarm(ws)    # first: this silences a probe that is still in Cabinet Vision's memory
    result = {"dry_run": bool(dry_run), "disarmed": not dry_run, "probes": []}
    for entry in [e for e in ws.ledger()["created"] if e.get("kind") == "probe"]:
        row = db.get_script(entry["id"])
        if row is None:
            result["probes"].append({"id": entry["id"], "state": "missing from the database"})
            continue
        db.set_code(entry["id"], entry["rguid"], PROBE_OFF_CODE, dry_run=dry_run)
        db.set_disabled(entry["id"], True, rguid=entry["rguid"], dry_run=dry_run)
        if not dry_run:
            ws.update_created(entry["id"], status="off")
        result["probes"].append({"id": entry["id"], "state": "off"})
    # an out-of-date working copy would make the program offer to put the probe back
    result["working_copies"] = _drafts.set_aside(ws, PROBE_NAME, PROBE_OFF_CODE, dry_run=dry_run)
    result["next_steps"] = ("The switch file is gone, so the probe does nothing even if Cabinet Vision still "
                            "holds the old copy. That copy goes away once Cabinet Vision loads its "
                            "scripts again (in the User Created Standards screen open any script and "
                            "close it so the list is saved).")
    return result


def cmd_probe_make(ws, kit_data_dir, user_code, out_path, level="tree", clipboard=False, minutes=30):
    """Write the probe to a file for a user who installs it by hand, and arm the switch."""
    system_names = inventory.probe_names(ws)
    names = collect_names(kit_data_dir, user_code, extra=system_names)
    expiry = expiry_in(minutes)
    code = build_probe(names, str(ws.dump_path), str(ws.switch_path), level=level, clipboard=clipboard,
                       expiry_ms=expiry)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="ascii", newline="") as fh:
        fh.write(code)
    arm(ws, minutes, expiry_ms=expiry)
    steps = [
        "In Cabinet Vision open User Created Standards and add a new UCS: type JavaScript, action Modify.",
        "Apply it to CAB (any cabinet) and paste the text of %s as its code." % out.name,
        "Put it last in the list, then close the screen so Cabinet Vision loads it.",
        "Move a cabinet (or reopen the job). The report goes to the dump file%s."
        % (" and to the clipboard" if clipboard else ""),
        "Run grab (from the file, or from the clipboard if the probe was built with the clipboard call).",
        "Afterwards switch the script off in the list (or delete it). A probe left running can crash "
        "Cabinet Vision, and the clipboard call is the usual cause.",
    ]
    return {"path": str(out), "chars": len(code), "names": len(names), "system_names": len(system_names), "level": level,
            "clipboard": bool(clipboard), "armed_until": _utc_iso(_armed_until_ms(ws)), "steps": steps}


def _read_clipboard():
    cmd = "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; Get-Clipboard -Raw"
    last = "PowerShell was not found"
    for exe in ("powershell", "pwsh"):
        try:
            p = subprocess.run([exe, "-NoProfile", "-NonInteractive", "-Command", cmd],
                               capture_output=True, timeout=30)
        except (OSError, subprocess.SubprocessError) as e:
            last = str(e)
            continue
        if p.returncode == 0:
            return p.stdout.decode("utf-8", errors="replace")
        last = p.stderr.decode("utf-8", errors="replace").strip()
    raise ProbeError("cannot read the clipboard: %s" % last)


def _read_file_text(path):
    data = Path(path).read_bytes()
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    return data.decode("utf-8-sig", errors="replace")


def latest_dump(ws):
    """The newest grabbed dump saved under ws.dumps_dir, parsed, or None."""
    d = Path(ws.dumps_dir)
    files = sorted(d.glob("dump_*.txt")) if d.is_dir() else []
    return parse_dump(_read_file_text(files[-1])) if files else None


def cmd_grab(ws, source="file"):
    """source: "file" (ws.dump_path) | "clipboard" | "-" (stdin) | a path."""
    if source == "file":
        try:
            text = _read_file_text(ws.dump_path)
        except OSError:
            raise ProbeError("no report file yet (%s). The probe has not run since it was armed."
                             % ws.dump_path)
    elif source == "clipboard":
        text = _read_clipboard()
    elif source == "-":
        text = sys.stdin.read()
    else:
        try:
            text = _read_file_text(source)
        except OSError as e:
            raise ProbeError("cannot read %s: %s" % (source, e))
    dump = parse_dump(text)
    if not dump["header"] or dump["header"].get("version") != 1:
        raise ProbeError("the text is not a cv-ucs-kit dump (no '#cvk-dump 1' line found)")
    ws.ensure()
    path = Path(ws.dumps_dir) / ("dump_%s.txt" % _workspace.utc_stamp())
    n = 1
    while path.exists():
        n += 1
        path = Path(ws.dumps_dir) / ("dump_%s_%d.txt" % (_workspace.utc_stamp(), n))
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(text.lstrip(BOM).splitlines()) + "\n")
    counts = dump_counts(dump)
    return {"source": source, "saved": str(path), "written": dump["header"].get("written", ""),
            "runs": dump["header"].get("runs"), "cabinets": counts["cabinets"],
            "objects": counts["objects"], "cabinet_ids": list(dump["cabinets"]),
            "cut_notes": dump["notes"]}
