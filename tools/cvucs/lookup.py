"""Lookup logic: pure functions returning data plus text formatters."""
import re

from . import search, store

ORIGINS = ("system", "catalog", "attribute", "user", "ucs", "other")
PARAM_KEYS = ["name", "aliases", "description", "type", "applies_to", "values"]
PART_KEYS = ["code", "display", "group"]
NODE_KEYS = ["code", "label", "help_name", "kind"]
API_KEYS = ["name", "owner", "signature", "description"]
EX_KEYS = ["title", "file", "tags", "applies_to", "language", "ucs_type"]
SECTION_NOTE = ("Note: section names may be numbered variants "
                "(e.g. Face2, Case2) in real jobs.")


def short(text, n=90):
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[:n - 3].rstrip() + "..."


# ---------------------------------------------------------------- param
def param_items():
    items = []
    for fname, kind in (("system_parameters", "system"),
                        ("material_parameters", "material")):
        for it in store.load(fname).get("items", []):
            it = dict(it)
            it["kind"] = it.get("kind") or kind
            items.append(it)
    return items


def param_search(query, limit=10):
    return search.find_scored(param_items(), query, PARAM_KEYS, limit)


def param_pool():
    pool = []
    for it in param_items():
        pool.append(it["name"])
        pool.extend(it.get("aliases", []) or [])
    return pool


def format_param_full(it):
    lines = [it["name"]]
    if it.get("aliases"):
        lines.append("Aliases: " + ", ".join(it["aliases"]))
    lines.append("Kind: " + it.get("kind", ""))
    if it.get("description"):
        lines.append(it["description"])
    for label, key in (("Type", "type"), ("Valid range", "valid_range"),
                       ("Applies to", "applies_to"), ("Values", "values"),
                       ("Visibility", "visibility")):
        if it.get(key):
            lines.append("%s: %s" % (label, it[key]))
    return "\n".join(lines)


def format_param_line(it):
    return "%s (%s) — %s" % (it["name"], it.get("kind", ""),
                             short(it.get("description", "")))


# ----------------------------------------------------------------- part
def part_items():
    return store.load("part_names").get("items", [])


def part_search(query, limit=10):
    return search.find_scored(part_items(), query, PART_KEYS, limit)


def part_pool():
    pool = []
    for it in part_items():
        pool.append(it["code"])
        pool.append(it.get("display", ""))
    return [p for p in pool if p]


def tree_nodes():
    return store.load_optional("tree").get("nodes", {}) or {}


def part_tree_search(query, nodes, skip_codes=(), limit=10):
    """Tree nodes matching the words by code, label, kind or help name. Nodes the
    help names (in_help) belong to the part list and are skipped, as is any code in
    skip_codes. Returns [(tier, code, node)]."""
    skip = {c.lower() for c in skip_codes}
    items = []
    for code, node in nodes.items():
        if node.get("in_help") is True or code.lower() in skip:
            continue
        items.append({"code": code, "label": node.get("label", ""),
                      "help_name": node.get("help_name", ""),
                      "kind": node.get("kind", "")})
    hits = search.find_scored(items, query, NODE_KEYS, limit)
    return [(t, it["code"], nodes[it["code"]]) for t, it in hits]


def format_node_line(code, node):
    return "%s — %s [%s]" % (code, node.get("label") or "(not in the help\x27s part list)",
                                 node.get("kind", ""))


def node_part_json(code, node):
    return {"code": code, "label": node.get("label", ""), "kind": node.get("kind", ""),
            "in_part_list": False,
            "parents": [p for p, _n in sorted((node.get("parents") or {}).items(),
                                              key=lambda kv: (-kv[1], kv[0]))[:5]],
            "children": [c for c, _n in sorted((node.get("children") or {}).items(),
                                               key=lambda kv: (-kv[1], kv[0]))[:8]]}


def resolve_node(nodes, name):
    """Case-insensitive node code lookup; variants (Face2) map to the base node."""
    low = name.strip().lower()
    for code in nodes:
        if code.lower() == low:
            return code
    for code, node in nodes.items():
        if low in [v.lower() for v in node.get("variants", []) or []]:
            return code
    return None


def part_tree_info(code, nodes):
    node_code = resolve_node(nodes, code)
    if not node_code:
        return None
    node = nodes[node_code]
    parents = sorted((node.get("parents") or {}).items(),
                     key=lambda kv: (-kv[1], kv[0]))
    return {"node": node_code, "kind": node.get("kind", ""),
            "parents": [p for p, _n in parents[:5]]}


def format_part_full(it, info):
    lines = [it["code"], "Name: " + it.get("display", "")]
    if it.get("group"):
        lines.append("Group: " + it["group"])
    if info:
        lines.append("Kind: " + info["kind"])
        if info["parents"]:
            lines.append("Usual parents: " + ", ".join(info["parents"]))
    return "\n".join(lines)


def format_part_line(it):
    return "%s — %s [%s]" % (it["code"], it.get("display", ""), it.get("group", ""))


# ----------------------------------------------------------------- tree
def format_counts(d, limit=None):
    pairs = sorted(d.items(), key=lambda kv: (-kv[1], kv[0]))
    if limit:
        pairs = pairs[:limit]
    return ", ".join("%s (%d)" % (k, n) for k, n in pairs)


def format_origin(origin):
    """Who put the parameter there, when the job says so. 'other' (no origin flag,
    i.e. the program's own parameters) is left out unless it is mixed with others."""
    parts = ["%s %d" % (o, origin[o]) for o in ORIGINS if origin.get(o)]
    if len(parts) == 1 and origin.get("other"):
        return ""
    return ", ".join(parts)


def operation_names():
    """Operation names the help lists for 'For Each <NAME> Operation'."""
    return store.load_optional("ucs_m").get("operation_names", []) or []


def find_operation_name(query):
    low = query.strip().lower()
    for it in operation_names():
        if it["name"].lower() == low:
            return it
    return None


def format_operation_name(it):
    lines = [it["name"], "Kind: operation name [help]", "Group: " + it.get("group", "")]
    if it.get("description"):
        lines.append("Meaning: " + it["description"])
    lines.append("Use: For Each %s Operation" % it["name"])
    return "\n".join(lines)


def format_node_as_part(code, node):
    """A tree node that the help's part list does not name (DOR, DOR_OPEN, ROUTE...)."""
    note = "(not in the help's part-name list; seen in real job trees)"
    if node.get("label"):
        lines = [code, "Name: " + node["label"], note]
    else:
        lines = [code, "Name: " + note]
    lines.append("Kind: " + node.get("kind", ""))
    parents = sorted((node.get("parents") or {}).items(), key=lambda kv: (-kv[1], kv[0]))
    if parents:
        lines.append("Usual parents: " + ", ".join(p for p, _n in parents[:5]))
    children = sorted((node.get("children") or {}).items(), key=lambda kv: (-kv[1], kv[0]))
    if children:
        lines.append("Usual children: " + ", ".join(c for c, _n in children[:8]))
    lines.append("More: ucs.py tree %s" % code)
    return "\n".join(lines)


def sorted_params(node):
    return sorted((node.get("params") or {}).items(),
                  key=lambda kv: (-kv[1].get("count", 0), kv[0]))


def format_tree_node(code, node, show_all=False):
    lines = [code]
    if node.get("label"):
        lines.append("Label: " + node["label"])
    lines.append("Kind: " + node.get("kind", ""))
    if node.get("help_name"):
        lines.append("Help name: %s [%s]" % (node["help_name"], node.get("help_group", "")))
    elif node.get("in_help") is False:
        lines.append("Help name: (not in the help's part-name list)")
    if node.get("classes"):
        lines.append("Classes: " + format_counts(node["classes"]))
    lines.append("Seen: %s time(s) in %s job(s)" % (node.get("count", 0), node.get("jobs", 0)))
    if node.get("variants"):
        lines.append("Variants: " + ", ".join(node["variants"]))
    lines.append("Parents: " + (format_counts(node.get("parents") or {}) or "(none)"))
    lines.append("Children: " + (format_counts(node.get("children") or {}) or "(none)"))
    params = sorted_params(node)
    total = len(params)
    shown = params if show_all else params[:25]
    if total:
        head = "Parameters: %d" % total
        if not show_all and total > 25:
            head += " (top 25 by count; --all shows all)"
        lines.append(head)
        for name, p in shown:
            org = format_origin(p.get("origin") or {})
            note = "" if p.get("documented", True) else " [not in the help]"
            lines.append("  %s - %d%s%s" % (name, p.get("count", 0),
                                            " (%s)" % org if org else "", note))
    else:
        lines.append("Parameters: (none)")
    return "\n".join(lines)


def tree_json(code, node, show_all=False):
    d = dict(node)
    d["code"] = code
    params = sorted_params(node)
    d["params"] = dict(params if show_all else params[:25])
    d["params_total"] = len(params)
    return d


# ----------------------------------------------------------------- path
def find_paths(nodes, a, b, max_paths=20):
    """Shortest chains from a to b. Returns (direction, [chain, ...]); chains are
    listed parent -> child. direction is 'down', 'up' (b is an ancestor of a) or
    None."""
    if a == b:
        return "down", [[a]]
    for direction, top, bottom in (("down", a, b), ("up", b, a)):
        chains = _ranked_chains(nodes, top, bottom, max_paths)
        if chains:
            return direction, chains
    return None, []


MAX_PATH_DEPTH = 8


def edge_share(nodes, parent, child):
    """How typical `parent` is as the parent of `child`: this edge's count over
    all of the child's parent counts (0..1)."""
    parents = nodes.get(child, {}).get("parents") or {}
    total = sum(parents.values())
    return (parents.get(parent, 0) / float(total)) if total else 0.0


def chain_share(nodes, chain):
    share = 1.0
    for parent, child in zip(chain, chain[1:]):
        share *= edge_share(nodes, parent, child)
    return share


def _ranked_chains(nodes, top, bottom, max_paths):
    """Every simple parent -> child chain from top to bottom (walked upward from
    bottom), most typical first. The shortest chain is often NOT the usual one
    (an opening can sit directly under an odd parent in a few jobs), so chains
    are ranked by how common each step is in real jobs, not by length."""
    found = []
    budget = [20000]

    def walk(node, tail, seen):
        if budget[0] <= 0 or len(tail) > MAX_PATH_DEPTH:
            return
        budget[0] -= 1
        if node == top:
            found.append([top] + tail)
            return
        for parent in (nodes.get(node, {}).get("parents") or {}):
            if parent in nodes and parent not in seen:
                walk(parent, [node] + tail, seen | {parent})

    walk(bottom, [], {bottom})
    found.sort(key=lambda c: (-chain_share(nodes, c), len(c), c))
    # one-off placements (under 1% of real cases) only mislead next to a usual chain
    usual = [c for c in found if chain_share(nodes, c) >= 0.01]
    return (usual or found)[:max_paths]


def format_paths(a, b, direction, chains, nodes=None):
    lines = []
    if direction == "up":
        lines.append("%s is an ancestor of %s (no downward path from %s); chains are parent -> child." % (b, a, a))
    for i, chain in enumerate(chains, 1):
        typical = ""
        if nodes is not None:
            typical = ", in %.0f%% of real placements" % (100.0 * chain_share(nodes, chain))
        if len(chains) > 1:
            lines.append("Path %d of %d (%d steps%s)%s:" % (
                i, len(chains), len(chain) - 1, typical, " - the usual one" if i == 1 else ""))
        else:
            lines.append("Path (%d steps%s):" % (len(chain) - 1, typical))
        for depth, code in enumerate(chain):
            lines.append("  " * (depth + 1) + code)
        lines.append("UCS path: " + ".".join(chain))
    lines.append(SECTION_NOTE)
    return "\n".join(lines)


# ------------------------------------------------------------------ api
def api_entries():
    js = store.load("js_api")
    m = store.load("ucs_m")
    out = []
    for oname, obj in (js.get("objects") or {}).items():
        out.append({"lang": "js", "category": "object", "name": oname, "owner": "",
                    "signature": "", "description": obj.get("description", ""), "source": ""})
        for p in obj.get("properties", []) or []:
            out.append({"lang": "js", "category": "property", "name": p["name"],
                        "owner": oname, "signature": "%s: %s" % (p["name"], p.get("type", "")),
                        "description": p.get("description", ""), "source": p.get("source", "")})
        for me in obj.get("methods", []) or []:
            sig = me.get("signature", me["name"])
            if me.get("returns"):
                sig += " -> " + me["returns"]
            out.append({"lang": "js", "category": "method", "name": me["name"],
                        "owner": oname, "signature": sig,
                        "description": me.get("description", ""), "source": me.get("source", "")})
    for g in js.get("globals", []) or []:
        out.append({"lang": "js", "category": "global", "name": g["name"], "owner": "",
                    "signature": g.get("signature", g["name"]),
                    "description": g.get("description", ""), "source": g.get("source", "")})
    for c in js.get("constants", []) or []:
        out.append({"lang": "js", "category": "constant", "name": c["name"],
                    "owner": c.get("group", ""),
                    "signature": ("%s = %s" % (c["name"], c["value"])
                                  if c.get("value") is not None
                                  else "%s (number not documented)" % c["name"]),
                    "description": c.get("description", ""), "source": c.get("source", "")})
    for f in m.get("functions", []) or []:
        out.append({"lang": "m", "category": "function", "name": f["name"], "owner": "",
                    "signature": f.get("signature", f["name"]),
                    "description": f.get("description", ""), "example": f.get("example", "")})
    for s in m.get("statements", []) or []:
        out.append({"lang": "m", "category": "statement", "name": s["name"], "owner": "",
                    "signature": s.get("syntax", ""), "description": s.get("description", "")})
    for v in m.get("value_types", []) or []:
        desc = (v.get("name", "") + ". " + v.get("description", "")).strip(". ")
        out.append({"lang": "m", "category": "value type", "name": v["tag"], "owner": "",
                    "signature": "<%s>" % v["tag"], "description": desc})
    dims = [str(c) for c in m.get("dim_classes", []) or []]
    fes = [str(c) for c in m.get("for_each_classes", []) or []]
    for c in dims:
        out.append({"lang": "m", "category": "Dim class", "name": c, "owner": "",
                    "signature": "Dim <Name> As New %s" % c,
                    "description": "Creates a new %s as a child of the object the script runs on. Then set "
                                   "<Name>.Visible, <Name>.NAME, the position X Y Z and the size DX DY DZ; "
                                   "Part, Hardware, Pull, Hinge, HingePlate, Guide and Molding also need "
                                   "<Name>.MatID. Guide: reference/04-ucs-m-language.md (Dim), "
                                   "reference/09-patterns.md patterns 3 to 6. All Dim classes: %s."
                                   % (c, ", ".join(dims))})
    for c in fes:
        out.append({"lang": "m", "category": "For Each class", "name": c, "owner": "",
                    "signature": "For Each <names> %s" % c,
                    "description": "Class word that ends the For Each line. Which part codes go with which "
                                   "class: reference/03-parts-catalog.md section 6. All For Each classes: %s."
                                   % ", ".join(fes)})
    return out


def api_search(query, limit=10):
    entries = api_entries()
    q = query.strip()
    if re.match(r"^[A-Za-z_]\w*\.[A-Za-z_]\w*$", q):
        owner, member = q.split(".", 1)
        sub = [e for e in entries if e["owner"].lower() == owner.lower()]
        hits = search.find_scored(sub, member, API_KEYS, limit)
        if hits:
            return hits
    return search.find_scored(entries, q, API_KEYS, limit)


def api_pool():
    return [e["name"] for e in api_entries()]


def format_api_entry(e, full=False):
    """One entry. full=True prints the whole description (parameters, the help's
    example, notes) instead of the first 160 characters."""
    lang = "JS" if e["lang"] == "js" else "UCS:M"
    label = e["category"]
    name = e["name"]
    if e["owner"] and e["category"] in ("property", "method"):
        name = "%s.%s" % (e["owner"], e["name"])
    head = "[%s] %s %s" % (lang, label, name)
    if e["signature"] and e["category"] not in ("object",):
        head += "  " + e["signature"]
    elif e["category"] == "constant":
        head += "  " + e["signature"]
    lines = [head]
    if e.get("description"):
        if full:
            lines.extend("    " + ln for ln in e["description"].splitlines() if ln.strip())
        else:
            lines.append("    " + short(e["description"], 160))
    if e.get("example"):
        lines.append("    Example: " + e["example"])
    if e.get("source") == "probed":
        lines.append("    (source: probed)")
    return "\n".join(lines)


# ------------------------------------------------------------- examples
def example_items():
    path = store.examples_dir() / "index.json"
    try:
        import json
        with open(str(path), "r", encoding="utf-8-sig") as fh:
            return json.load(fh).get("items", [])
    except FileNotFoundError:
        raise FileNotFoundError("examples index not found: %s" % path)


def example_search(query, limit=10):
    items = example_items()
    if not query.strip():
        return [(0, it) for it in items[:limit if limit > 0 else None]]
    return search.find_scored(items, query, EX_KEYS, limit)


def example_pool():
    pool = []
    for it in example_items():
        pool.append(it.get("title", ""))
        pool.append(it.get("file", ""))
    return [p for p in pool if p]


def format_example(it):
    lines = [it.get("title", it.get("file", ""))]
    lines.append("  file: %s | language: %s | UCS type: %s | applies to: %s | pre-build: %s" % (
        it.get("file", ""), it.get("language", ""), it.get("ucs_type", ""),
        it.get("applies_to", ""), "yes" if it.get("prebuild") else "no"))
    if it.get("tags"):
        lines.append("  tags: " + ", ".join(it["tags"]))
    return "\n".join(lines)


def read_example(name):
    """Return the text of an example file (name only, no directories)."""
    base = store.examples_dir()
    path = base / re.split(r"[\\/]", name)[-1]
    with open(str(path), "r", encoding="utf-8-sig") as fh:
        return fh.read()
