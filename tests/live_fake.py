"""In-memory stand-in for cvlive.db.Database, with the same methods and the same row shape.

Used by every live-tool test so that no test needs a SQL Server.
"""
import copy
import hashlib
import uuid


def code_sha(code):
    """Same fingerprint the real Database reports: SHA-256 of the UTF-16LE bytes, upper-case hex."""
    return hashlib.sha256((code or "").encode("utf-16-le")).hexdigest().upper()


class DbError(Exception):
    pass


def make_row(ucs_id, ordinal, name, code="", **kw):
    row = {
        "id": ucs_id, "ordinal": ordinal, "name": name, "type_id": 2, "type": "Modify",
        "object_type_id": 1, "object_guid": None, "link_to_type_id": 1, "link_to_guid": None,
        "assembly_name": "*", "part_material_id": 0, "part_display": False, "library_part": "",
        "code": code, "code_modified": True, "disabled": False, "prebuild": False,
        "rguid": str(uuid.uuid4()).upper(), "contributor_id": 0, "last_update": "2026-01-01 00:00:00",
        "apply_type": None, "macro_type": 0, "ucs_library": False, "apply_condition": None,
        "variables": [], "children": {},
    }
    row.update(kw)
    return row


class FakeDatabase:
    TYPES = {1: "Add", 2: "Modify", 3: "Delete", 4: "Divider"}

    def __init__(self, rows=None, server="FAKE", database="CVData"):
        self.server, self.database = server, database
        self.rows = [copy.deepcopy(r) for r in (rows or [])]
        self.writes = []            # log of (method, args) for assertions
        self.system = {}            # kind -> list of dict rows, set by tests (system_rows)
        self.system_broken = set()  # kinds that fail like a missing table

    # ---------------------------------------------------------------- helpers
    def _find(self, ucs_id):
        for r in self.rows:
            if r["id"] == int(ucs_id):
                return r
        return None

    def _guard(self, ucs_id, rguid):
        r = self._find(ucs_id)
        if r is None or (rguid is not None and r["rguid"].upper() != str(rguid).upper()):
            raise DbError("row %s not found (or its rGUID does not match)" % ucs_id)
        return r

    def _next_id(self):
        return max([r["id"] for r in self.rows] or [0]) + 1

    def _commit(self, dry_run, snapshot):
        if dry_run:
            self.rows = snapshot

    @staticmethod
    def _summary(r):
        s = {k: v for k, v in r.items() if k not in ("code", "variables", "children")}
        s["code_len"] = len(r["code"] or "")
        s["code_sha256"] = code_sha(r["code"])
        return s

    # ---------------------------------------------------------------- reads
    def ping(self):
        return {"server": self.server, "database": self.database, "scripts": len(self.rows),
                "can_insert": True, "can_update": True}

    def list_scripts(self):
        return [self._summary(r) for r in sorted(self.rows, key=lambda r: r["ordinal"])]

    def get_script(self, ucs_id):
        r = self._find(ucs_id)
        return copy.deepcopy(r) if r else None

    def system_rows(self, kind, name=None, limit=200):
        if kind in self.system_broken:
            raise DbError("Invalid object name for %s" % kind)
        rows = copy.deepcopy(self.system.get(kind, []))
        if kind == "param_uses":
            if name is None:
                raise DbError("param_uses needs a parameter name")
            rows = [r for r in rows if "name" not in r or r["name"] == name]
        return rows

    def fingerprint(self):
        return {r["id"]: {"ordinal": r["ordinal"], "disabled": r["disabled"], "name": r["name"],
                          "code_sha256": code_sha(r["code"])} for r in self.rows}

    # ---------------------------------------------------------------- writes
    def insert_script(self, row, dry_run=False):
        snap = copy.deepcopy(self.rows)
        new = make_row(self._next_id(), max([r["ordinal"] for r in self.rows] or [0]) + 1,
                       row["name"], row.get("code", ""))
        for k in ("type_id", "macro_type", "apply_type", "apply_condition", "disabled", "prebuild"):
            if k in row:
                new[k] = row[k]
        new["type"] = self.TYPES.get(new["type_id"], "")
        self.rows.append(new)
        self.writes.append(("insert_script", new["id"], dry_run))
        out = {"id": new["id"], "rguid": new["rguid"], "ordinal": new["ordinal"]}
        self._commit(dry_run, snap)
        return out

    def fork_script(self, ucs_id, new_name, dry_run=False):
        snap = copy.deepcopy(self.rows)
        orig = self._guard(ucs_id, None)
        was_disabled = bool(orig["disabled"])
        for r in self.rows:
            if r["ordinal"] > orig["ordinal"]:
                r["ordinal"] += 1
        new = copy.deepcopy(orig)
        new.update(id=self._next_id(), ordinal=orig["ordinal"] + 1, name=new_name,
                   rguid=str(uuid.uuid4()).upper(), disabled=was_disabled)
        orig["disabled"] = True
        self.rows.append(new)
        self.writes.append(("fork_script", ucs_id, new["id"], dry_run))
        out = {"id": new["id"], "rguid": new["rguid"], "ordinal": new["ordinal"],
               "original_disabled": was_disabled}
        self._commit(dry_run, snap)
        return out

    def set_code(self, ucs_id, rguid, code, dry_run=False):
        snap = copy.deepcopy(self.rows)
        r = self._guard(ucs_id, rguid)
        r["code"], r["code_modified"] = code, True
        self.writes.append(("set_code", ucs_id, dry_run))
        self._commit(dry_run, snap)

    def set_disabled(self, ucs_id, disabled, rguid=None, dry_run=False):
        snap = copy.deepcopy(self.rows)
        r = self._guard(ucs_id, rguid)
        r["disabled"] = bool(disabled)
        self.writes.append(("set_disabled", ucs_id, bool(disabled), dry_run))
        self._commit(dry_run, snap)
