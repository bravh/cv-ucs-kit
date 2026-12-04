#!/usr/bin/env python3
"""Turn three Cabinet Vision help pages into JSON indexes (standard library only).

    python authoring/extract_help.py --help-root <HELP> --out data

Sources (relative to --help-root):
    Tips_Tricks_FAQs/UCS/System_Parameters.htm
    Tips_Tricks_FAQs/UCS/Material_Parameters.htm
    Tips_Tricks_FAQs/Parametric_Editing/Internal_Part_Names.htm

Outputs (in --out): system_parameters.json, material_parameters.json, part_names.json
"""
import argparse
import datetime
import json
import pathlib
import re
import sys
from html.parser import HTMLParser

SYSTEM_REL = "Tips_Tricks_FAQs/UCS/System_Parameters.htm"
MATERIAL_REL = "Tips_Tricks_FAQs/UCS/Material_Parameters.htm"
PARTS_REL = "Tips_Tricks_FAQs/Parametric_Editing/Internal_Part_Names.htm"

HEADINGS = ("h1", "h2", "h3")
FIELD_MAP = {
    "type": "type",
    "valid range": "valid_range",
    "applies to": "applies_to",
    "values": "values",
    "visibility": "visibility",
}
FIELDS = ["type", "valid_range", "applies_to", "values", "visibility"]
NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_:]*$")
BARE_NAME_RE = re.compile(r"^_?[A-Z][A-Z0-9_]+$")


def norm(text):
    """Collapse all whitespace (incl. non-breaking) to single spaces."""
    return " ".join(text.replace("\xa0", " ").split())


def norm_lines(text):
    """Normalise each line, drop empty lines, keep line structure."""
    lines = [norm(x) for x in text.split("\n")]
    return "\n".join(x for x in lines if x)


class Blocks(HTMLParser):
    """Flatten a help page into blocks.

    ("h1"|"h2"|"h3"|"p", text, href)  -- text is whitespace-normalised
    ("table", rows, "")               -- rows = [[cell text, ...], ...]; cell
                                         paragraphs are separated by newlines
    Only top-level tables are captured; text of nested tables is merged into
    the enclosing cell.
    """

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []
        self.buf = None
        self.tag = None
        self.href = ""
        self.depth = 0
        self.rows = None
        self.row = None
        self.cell = None
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        elif tag == "table":
            self.depth += 1
            if self.depth == 1:
                self.rows = []
        elif tag == "tr" and self.depth == 1:
            self.row = []
        elif tag in ("td", "th") and self.depth == 1:
            self.cell = []
        elif tag in HEADINGS + ("p",) and self.depth == 0 and self.buf is None:
            self.buf = []
            self.tag = tag
            self.href = ""
        elif tag == "a" and self.buf is not None and not self.href:
            self.href = dict(attrs).get("href") or ""
        elif tag in ("p", "br", "div", "li") and self.cell is not None:
            self.cell.append("\n")
        elif tag == "br" and self.buf is not None:
            self.buf.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
        elif tag == self.tag and self.buf is not None and self.depth == 0:
            self.blocks.append((tag, norm("".join(self.buf)), self.href))
            self.buf = None
            self.tag = None
        elif tag in ("td", "th") and self.depth == 1 and self.cell is not None:
            self.row.append(norm_lines("".join(self.cell)))
            self.cell = None
        elif tag == "tr" and self.depth == 1 and self.row is not None:
            self.rows.append(self.row)
            self.row = None
        elif tag == "table":
            if self.depth == 1:
                self.blocks.append(("table", self.rows, ""))
                self.rows = None
            self.depth = max(0, self.depth - 1)

    def handle_data(self, data):
        if self.skip:
            return
        if self.cell is not None:
            self.cell.append(data)
        elif self.buf is not None:
            self.buf.append(data)


def parse_blocks(path):
    parser = Blocks()
    parser.feed(pathlib.Path(path).read_text(encoding="utf-8", errors="replace"))
    parser.close()
    return parser.blocks


def empty_item(name, kind, section=""):
    return {"name": name, "aliases": [], "description": "", "type": "",
            "valid_range": "", "applies_to": "", "values": "", "visibility": "",
            "section": section, "kind": kind}


def apply_table(item, rows, extras):
    """Fill item fields from a [label, value] table; unknown labels go to extras."""
    for row in rows:
        if len(row) < 2:
            continue
        label = norm(row[0]).rstrip(":").strip()
        value = "\n".join(x for x in row[1:] if x)
        field = FIELD_MAP.get(label.lower())
        if field:
            if not item[field]:
                item[field] = value
        elif label and value:
            extras.append("%s: %s" % (label, value))


def build_description(paras, extras):
    parts = [p for p in paras if p]
    parts.extend(extras)
    return "\n".join(parts)


# --------------------------------------------------------------------------
# System parameters
# --------------------------------------------------------------------------

def split_heading(text):
    """'_BEADPRF or _BDPRF' -> ('_BEADPRF', ['_BDPRF']); stray spaces removed."""
    pieces = [re.sub(r"\s+", "", p) for p in re.split(r"\s+or\s+", norm(text))]
    pieces = [p for p in pieces if p]
    if not pieces:
        return "", []
    return pieces[0], pieces[1:]


def split_system_entries(blocks, notes):
    """Group blocks into entries: (heading, href, [content blocks], origin)."""
    entries = []
    cur = None
    for kind, val, href in blocks:
        if kind == "h2":
            cur = {"heading": val, "href": href, "body": [], "origin": "h2"}
            entries.append(cur)
        elif kind == "h1":
            cur = None
        elif cur is not None:
            # A bare NAME paragraph that follows a finished table and precedes
            # a description paragraph starts a new entry whose heading was
            # not marked up as <h2> (e.g. TOPANG after TOOLID).
            if (kind == "p" and BARE_NAME_RE.match(val)
                    and any(b[0] == "table" for b in cur["body"])):
                notes.append("promoted paragraph %r to entry (follows %r)"
                             % (val, cur["heading"]))
                cur = {"heading": val, "href": "", "body": [], "origin": "p"}
                entries.append(cur)
                continue
            cur["body"].append((kind, val, href))
    return entries


def extract_system(path, report):
    blocks = parse_blocks(path)
    notes = report["notes"]
    items = []
    for entry in split_system_entries(blocks, notes):
        name, aliases = split_heading(entry["heading"])
        if not name or not NAME_RE.match(name) or not all(NAME_RE.match(a) for a in aliases):
            report["unparsed"].append("system: %r" % entry["heading"])
            continue
        item = empty_item(name, "system")
        item["aliases"] = aliases
        paras = []
        extras = []
        has_table = False
        for kind, val, _ in entry["body"]:
            if kind == "p":
                if val:
                    paras.append(val)
            elif kind == "table":
                has_table = True
                apply_table(item, val, extras)
        if not has_table:
            report["no_table"].append(name)
        if not paras and not extras:
            note = "No description in the source help page"
            if entry["href"]:
                note += " (heading links to %s)" % entry["href"]
            paras = [note + "."]
            report["no_description"].append(name)
        item["description"] = build_description(paras, extras)
        items.append(item)
    return items


# --------------------------------------------------------------------------
# Material parameters
# --------------------------------------------------------------------------

DESC_START_RE = re.compile(r"^(Specifies|Returns|Indicates|Defines)\b", re.I)
LIST_ITEM_RE = re.compile(r"^(_?[A-Za-z][A-Za-z0-9_]*)\s+-\s+(.+)$")


def looks_like_name(text):
    return (bool(text) and " " not in text and len(text) <= 32
            and bool(re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", text)))


def extract_material(path, report):
    """Walk h2/h3 headings.

    The page is not consistently levelled: a section can be an h2 or an h3
    (e.g. "Drawer Guide", "Leg", "Miscellaneous" are h3 labels without a
    parameter of their own), parameter names are h3 headings, but some are
    plain paragraphs (_PREASM, Height).  A heading group is: heading + the
    paragraphs and table up to the next heading.
    """
    blocks = parse_blocks(path)
    groups = []  # {level, heading, paras, tables}
    cur = None
    for kind, val, _ in blocks:
        if kind in ("h2", "h3"):
            cur = {"level": kind, "heading": val, "paras": [], "tables": []}
            groups.append(cur)
        elif kind == "h1":
            cur = None
        elif cur is not None:
            if kind == "p" and val:
                cur["paras"].append(val)
            elif kind == "table":
                cur["tables"].append(val)

    items = []
    section = ""
    for g in groups:
        heading = g["heading"]
        paras = list(g["paras"])
        tables = g["tables"]
        is_h2 = g["level"] == "h2"
        if tables:
            # Parameter with a table. Name = heading (h3) unless the heading
            # is really a section label and the name is the first paragraph.
            name_from_para = (
                len(paras) >= 2 and looks_like_name(paras[0])
                and not DESC_START_RE.match(paras[0])
            ) or (is_h2 and paras and looks_like_name(paras[0])
                  and not DESC_START_RE.match(paras[0]))
            if name_from_para:
                if heading:
                    section = heading
                name = paras.pop(0)
            else:
                if is_h2 or not heading:
                    report["unparsed"].append(
                        "material: table without parameter name under %r" % heading)
                    continue
                name = heading
            if not section:
                report["unparsed"].append("material: %r has no section" % name)
                continue
            item = empty_item(name, "material", section)
            extras = []
            for t in tables:
                apply_table(item, t, extras)
            item["description"] = build_description(paras, extras)
            items.append(item)
            continue
        if not heading:
            continue
        # No table: either a "_NAME - description" list or a section label.
        listed = [LIST_ITEM_RE.match(p) for p in paras]
        if paras and all(listed):
            section = heading
            for m in listed:
                item = empty_item(m.group(1), "material", section)
                item["description"] = m.group(2).strip()
                items.append(item)
            continue
        section = heading
        if paras:
            report["notes"].append(
                "material section %r has unstructured text: %s"
                % (heading, " | ".join(paras)[:120]))
    return items


# --------------------------------------------------------------------------
# Part names
# --------------------------------------------------------------------------

def extract_parts(path, report):
    blocks = parse_blocks(path)
    items = []
    group = ""
    for kind, val, _ in blocks:
        if kind == "h2":
            group = val
        elif kind == "table" and group:
            for row in val:
                cells = [c for c in row if c]
                if len(cells) != 2:
                    if cells:
                        report["unparsed"].append("parts: row %r in %r" % (row, group))
                    continue
                display, code = cells
                items.append({"code": re.sub(r"\s+", "", code),
                              "display": display, "group": group})
    return items


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------

def write_json(path, source, items):
    doc = {"source": source, "generated": datetime.date.today().isoformat(),
           "count": len(items), "items": items}
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n",
                    encoding="utf-8", newline="\n")


def dedupe(items, key, label, report):
    seen = {}
    out = []
    for it in items:
        k = key(it)
        if k in seen:
            report["duplicates"].append("%s: %s" % (label, k if isinstance(k, str) else "/".join(k)))
            continue
        seen[k] = it
        out.append(it)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--help-root", required=True, help="extracted help folder")
    ap.add_argument("--out", required=True, help="output folder (e.g. data)")
    args = ap.parse_args(argv)
    root = pathlib.Path(args.help_root)
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for rel in (SYSTEM_REL, MATERIAL_REL, PARTS_REL):
        if not (root / rel).is_file():
            print("missing source: %s" % (root / rel), file=sys.stderr)
            return 2

    report = {"unparsed": [], "no_table": [], "no_description": [],
              "duplicates": [], "notes": []}
    system = dedupe(extract_system(root / SYSTEM_REL, report),
                    lambda i: i["name"], "system", report)
    material = dedupe(extract_material(root / MATERIAL_REL, report),
                      lambda i: (i["section"], i["name"]), "material", report)
    parts = dedupe(extract_parts(root / PARTS_REL, report),
                   lambda i: i["code"], "parts", report)

    write_json(out / "system_parameters.json", SYSTEM_REL, system)
    write_json(out / "material_parameters.json", MATERIAL_REL, material)
    write_json(out / "part_names.json", PARTS_REL, parts)

    sections = sorted({i["section"] for i in material})
    print("system_parameters.json   %d items (%d with aliases)"
          % (len(system), sum(1 for i in system if i["aliases"])))
    print("material_parameters.json %d items in %d sections" % (len(material), len(sections)))
    print("part_names.json          %d items in %d groups"
          % (len(parts), len({i['group'] for i in parts})))
    for label, items in (("system", system), ("material", material)):
        empty = [i["name"] for i in items if not i["type"]]
        print("%s items with empty type: %d" % (label, len(empty)))
        if label == "system" and empty:
            print("  " + ", ".join(empty))
    for key, title in (("unparsed", "headings/rows NOT parsed"),
                       ("no_table", "system entries without a table"),
                       ("no_description", "entries without any description"),
                       ("duplicates", "duplicates dropped"),
                       ("notes", "notes")):
        print("%s: %d" % (title, len(report[key])))
        for line in report[key]:
            print("  " + line)
    print("material sections: " + "; ".join(sections))
    return 0


if __name__ == "__main__":
    sys.exit(main())
