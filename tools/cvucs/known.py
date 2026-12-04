"""Sets of known names, built from data/, used by the linters."""
from . import store


def _items(doc, key="items"):
    return doc.get(key, []) or []


class Known(object):
    def __init__(self):
        self.parts = set()
        self.tree_nodes = set()
        self.params = set()
        self.value_types = set()
        self.for_each_classes = set()
        self.dim_classes = set()
        self.operations = set()
        self.functions = set()
        self.keywords = set()
        self.js_members = set()
        self.js_globals = set()
        self.js_constants = set()

    @classmethod
    def from_data(cls):
        k = cls()
        for it in _items(store.load_optional("part_names")):
            if it.get("code"):
                k.parts.add(it["code"].upper())
        tree = store.load_optional("tree")
        for code, node in (tree.get("nodes") or {}).items():
            k.tree_nodes.add(code.upper())
            for v in node.get("variants", []) or []:
                k.tree_nodes.add(v.upper())
            for p in (node.get("params") or {}):
                k.params.add(p.upper())
        for fname in ("system_parameters", "material_parameters"):
            for it in _items(store.load_optional(fname)):
                if it.get("name"):
                    k.params.add(it["name"].upper())
                for a in it.get("aliases", []) or []:
                    if a:
                        k.params.add(a.upper())
        m = store.load_optional("ucs_m")
        for v in _items(m, "value_types"):
            if v.get("tag"):
                k.value_types.add(v["tag"].lower())
        k.for_each_classes = {x.lower() for x in _items(m, "for_each_classes")}
        k.dim_classes = {x.lower() for x in _items(m, "dim_classes")}
        k.keywords = {x.lower() for x in _items(m, "keywords")}
        k.operations = {o["name"].upper() for o in _items(m, "operation_names") if o.get("name")}
        for f in _items(m, "functions"):
            if f.get("name"):
                k.functions.add(f["name"].lower())
        js = store.load_optional("js_api")
        for obj in (js.get("objects") or {}).values():
            for p in obj.get("properties", []) or []:
                if p.get("name"):
                    k.js_members.add(p["name"])
            for me in obj.get("methods", []) or []:
                if me.get("name"):
                    k.js_members.add(me["name"])
        for g in _items(js, "globals"):
            if g.get("name"):
                k.js_globals.add(g["name"])
        for c in _items(js, "constants"):
            if c.get("name"):
                k.js_constants.add(c["name"])
        return k
