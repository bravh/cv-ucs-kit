#!/usr/bin/env python3
"""Export the UCS-related enumeration tables of CVData to data/enums.json.

    python authoring/export_enums.py --sql "localhost\\NAME" --out data/enums.json
    python authoring/export_enums.py --sql "localhost\\NAME" --sqlcmd "C:\\...\\SQLCMD.EXE" --out data/enums.json

Read-only: runs one SELECT ID, Name per table through sqlcmd (standard library only).
sqlcmd is found on PATH unless --sqlcmd is given.
"""
import argparse
import datetime
import json
import pathlib
import shutil
import subprocess
import sys

# json key -> reference table
TABLES = [
    ("assembly_class", "refUCSAssemblyClass"),
    ("assembly_type", "refUCSAssemblyType"),
    ("end_type", "refUCSEndType"),
    ("operation_type", "refOperationType"),
    ("ucs_type", "refUCSType"),
    ("ucs_object_type", "refUCSObjectType"),
    ("ucs_link_to_type", "refUCSLinkToType"),
    ("variable_type", "refUCSVariableType"),
    ("parameter_type", "refParameterType"),
]
SEP = "|"


def find_sqlcmd(explicit):
    if explicit:
        if not pathlib.Path(explicit).exists():
            raise SystemExit("sqlcmd not found at --sqlcmd path: %s" % explicit)
        return explicit
    found = shutil.which("sqlcmd") or shutil.which("SQLCMD.EXE")
    if not found:
        raise SystemExit("sqlcmd not found on PATH; pass --sqlcmd <path>")
    return found


def query_table(sqlcmd, server, database, table):
    """Return [{"id": int, "name": str}] for one table, ordered by ID."""
    sql = "SET NOCOUNT ON; SELECT ID, Name FROM %s ORDER BY ID" % table
    cmd = [sqlcmd, "-S", server, "-E", "-d", database, "-W", "-s", SEP,
           "-f", "65001", "-Q", sql]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out = proc.stdout.decode("utf-8", errors="replace")
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip() or out.strip()
        raise SystemExit("sqlcmd failed for %s: %s" % (table, err))
    rows = []
    for line in out.splitlines():
        line = line.strip("\r\n")
        if SEP not in line:
            continue
        head, name = line.split(SEP, 1)
        head = head.strip()
        if not head.lstrip("-").isdigit():  # header row, "--|----" rule, or message
            continue
        rows.append({"id": int(head), "name": name.strip()})
    if not rows:
        raise SystemExit("no rows returned for %s" % table)
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sql", required=True, help=r'SQL Server instance, e.g. "localhost\NAME"')
    ap.add_argument("--out", required=True, help="output JSON path, e.g. data/enums.json")
    ap.add_argument("--sqlcmd", help="path to sqlcmd (default: found on PATH)")
    ap.add_argument("--database", default="CVData")
    args = ap.parse_args(argv)

    sqlcmd = find_sqlcmd(args.sqlcmd)
    doc = {
        "source": "CVData reference tables (%s) on %s" % (
            ", ".join(t for _, t in TABLES), args.sql),
        "generated": "2026-12-04",
        "count": 0,
    }
    total = 0
    for key, table in TABLES:
        rows = query_table(sqlcmd, args.sql, args.database, table)
        doc[key] = rows
        total += len(rows)
        print("%-18s %-22s %3d rows" % (key, table, len(rows)))
    doc["count"] = total

    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print("wrote %s (%d entries)" % (out, total))
    return 0


if __name__ == "__main__":
    sys.exit(main())
