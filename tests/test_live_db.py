"""Tests for cvlive.db with an injected runner: no SQL Server is needed."""
import base64
import hashlib
import os
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))

from cvlive import db  # noqa: E402

HEB = "\u05e9\u05dc\u05d5\u05dd"          # a short generic Hebrew word
HOSTILE_NAME = "O'Brien " + HEB
HOSTILE_CODE = "x = 1\r\n'; DROP TABLE dbo.UCS; --\r\n" + HEB
GUID = "291bb432-0437-4c10-965a-e641f63eedb9"


def b64u(s):
    return base64.b64encode(s.encode("utf-16-le")).decode("ascii")


def hexu(s):
    return "CAST(0x%s AS nvarchar(max))" % s.encode("utf-16-le").hex().upper()


SCHEMA = {
    "UCS": [("ID", "bigint", 1), ("Ordinal", "smallint", 0), ("Name", "nvarchar", 0),
            ("UCSTypeID", "bigint", 0), ("Code", "nvarchar", 0), ("CodeModified", "bit", 0),
            ("Disabled", "bit", 0), ("rGUID", "uniqueidentifier", 0), ("LastUpdate", "datetime", 0),
            ("CodeBackup", "nvarchar", 0), ("ApplyCondition", "nvarchar", 0), ("Extra", "int", 0),
            ("Stamp", "timestamp", 0)],
    "UCSVariable": [("ID", "bigint", 1), ("UCSID", "bigint", 0), ("Name", "nvarchar", 0),
                    ("Prompt", "nvarchar", 0), ("VariableTypeID", "bigint", 0),
                    ("VariableValue", "nvarchar", 0), ("Modified", "bit", 0), ("Choices", "nvarchar", 0),
                    ("LastUpdate", "datetime", 0), ("rGUID", "uniqueidentifier", 0)],
    "UCSEnds": [("ID", "bigint", 1), ("UCSID", "bigint", 0), ("LeftEndTypeValue", "float", 0),
                ("Note", "nvarchar", 0), ("LastUpdate", "datetime", 0), ("rGUID", "uniqueidentifier", 0)],
}


def schema_lines(schema=SCHEMA):
    out = ["cvk_line", "--------"]
    for tab, cols in schema.items():
        for c, t, ident in cols:
            out.append("CVK_COL|%s|%s|%s|%d|0" % (tab, c, t, ident))
    return out


class Server:
    """Records every batch; answers by recognising the batch."""

    def __init__(self, schema=SCHEMA, write_result="CVK_RESULT|77|AAAAAAAA-0000-0000-0000-000000000001|5|0"):
        self.batches, self.schema, self.write_result = [], schema, write_result
        self.answers = []          # (substring, lines)

    def __call__(self, sql):
        self.batches.append(sql)
        for sub, lines in self.answers:
            if sub in sql:
                return list(lines)
        if "sys.columns" in sql:
            return schema_lines(self.schema)
        if "BEGIN TRAN" in sql:
            return [self.write_result]
        return []

    @property
    def writes(self):
        return [b for b in self.batches if "BEGIN TRAN" in b]


def ucs_cells(row, fields):
    """Encode a row the way the server does, so the reader can be tested on it."""
    cells = []
    for f in fields:
        key, kind = f[0], f[1]
        v = row.get(key)
        if kind == "text":
            cells.append(b64u(v or ""))
        elif kind == "textnull":
            cells.append("~" if v is None else "x" + b64u(v))
        elif kind == "bool":
            cells.append("~" if v is None else ("1" if v else "0"))
        else:
            cells.append("~" if v is None else str(v))
    return cells


BASE_ROW = {"id": 10, "ordinal": 3, "name": HOSTILE_NAME, "type_id": 2, "type": "Modify",
            "object_type_id": 1, "object_guid": None, "link_to_type_id": 1, "link_to_guid": None,
            "assembly_name": "*", "part_material_id": 0, "part_display": False, "library_part": "",
            "code_modified": True, "disabled": False, "prebuild": True, "rguid": GUID,
            "contributor_id": 0, "last_update": "2026-01-02 03:04:05.000", "apply_type": 1,
            "macro_type": 1, "ucs_library": False, "apply_condition": "CAB|DOR"}


class ReadTests(unittest.TestCase):
    def test_ping(self):
        srv = Server()
        srv.answers.append(("CVK_PING", ["cvk_line", "-----", "CVK_PING|190|1|0"]))
        r = db.Database("localhost\\NAME", runner=srv).ping()
        self.assertEqual(r, {"server": "localhost\\NAME", "database": "CVData", "scripts": 190,
                             "can_insert": True, "can_update": False})
        self.assertTrue(srv.batches[0].startswith("SET NOCOUNT ON;"))

    def test_list_scripts_decodes_and_hashes(self):
        fields = db._UCS_FIELDS + db._LIST_EXTRA
        short = dict(BASE_ROW, code_len=4, code_sha256=hashlib.sha256("abcd".encode("utf-16-le")).hexdigest().upper(),
                     _code_for_hash=None)
        long_code = "L" * 9000
        long_row = dict(BASE_ROW, id=11, ordinal=4, name="plain", apply_type=None, apply_condition=None,
                        disabled=True, code_len=9000, code_sha256="", _code_for_hash=long_code)
        lines = ["cvk_line", "-----"]
        for r in (short, long_row):
            lines.append("|".join(["CVK_S"] + ucs_cells(r, fields)))
        srv = Server()
        srv.answers.append(("CVK_S", lines))
        rows = db.Database("s", runner=srv).list_scripts()
        self.assertEqual([r["id"] for r in rows], [10, 11])
        a, b = rows
        self.assertEqual(a["name"], HOSTILE_NAME)
        self.assertEqual(a["rguid"], GUID.upper())
        self.assertIs(a["prebuild"], True)
        self.assertEqual(a["apply_type"], 1)
        self.assertEqual(a["apply_condition"], "CAB|DOR")
        self.assertIsNone(a["object_guid"])
        self.assertEqual(a["last_update"], "2026-01-02 03:04:05.000")
        self.assertNotIn("code", a)
        self.assertNotIn("_code_for_hash", a)
        self.assertEqual(a["code_sha256"], short["code_sha256"])
        # long code on a server that could not hash it: hashed here from the UTF-16LE bytes
        self.assertEqual(b["code_sha256"], hashlib.sha256(long_code.encode("utf-16-le")).hexdigest().upper())
        self.assertIsNone(b["apply_type"])
        self.assertIsNone(b["apply_condition"])
        self.assertIs(b["disabled"], True)
        # the same keys the fake database returns
        sys.path.insert(0, str(HERE))
        from live_fake import FakeDatabase, make_row
        fake = FakeDatabase([make_row(1, 1, "n")]).list_scripts()[0]
        self.assertEqual(set(a), set(fake))

    def test_select_is_ascii_and_single_batch(self):
        srv = Server()
        db.Database("s", runner=srv).list_scripts()
        sql = srv.batches[0]
        sql.encode("ascii")
        self.assertIn("HASHBYTES('SHA2_256'", sql)
        self.assertIn("8000", sql)                 # the old-server limit is covered
        self.assertNotRegex(sql.upper(), r"\b(INSERT|UPDATE|DELETE|DROP)\b")

    def test_fingerprint(self):
        fields = db._UCS_FIELDS + db._LIST_EXTRA
        r = dict(BASE_ROW, code_len=0, code_sha256="ab" * 32, _code_for_hash=None)
        srv = Server()
        srv.answers.append(("CVK_S", ["|".join(["CVK_S"] + ucs_cells(r, fields))]))
        fp = db.Database("s", runner=srv).fingerprint()
        self.assertEqual(fp, {10: {"ordinal": 3, "disabled": False, "name": HOSTILE_NAME,
                                   "code_sha256": "AB" * 32}})

    def test_get_script_round_trip(self):
        fields = db._UCS_FIELDS + [("code", "text", "")]
        row = dict(BASE_ROW, code=HOSTILE_CODE)
        lines = ["cvk_line", "-----", "|".join(["CVK_S"] + ucs_cells(row, fields)),
                 "cvk_line", "-----",
                 "|".join(["CVK_V", b64u("Width"), "x" + b64u("Prompt " + HEB), "4", "~", "0", "~"]),
                 "|".join(["CVK_V", b64u("Opt"), "~", "1", "x" + b64u("a|b"), "1", "x" + b64u("a|b|c")]),
                 "cvk_line", "-----",
                 "|".join(["CVK_C|UCSEnds", "ID:5", "UCSID:10", "LeftEndTypeValue:12.5", "Note:~",
                           "LastUpdate:2026-01-01 00:00:00.000", "rGUID:" + GUID])]
        srv = Server()
        srv.answers.append(("CVK_S", lines))
        d = db.Database("s", runner=srv)
        g = d.get_script("10")
        self.assertEqual(g["id"], 10)
        self.assertEqual(g["code"], HOSTILE_CODE)
        self.assertEqual(g["name"], HOSTILE_NAME)
        self.assertEqual(g["variables"][0], {"name": "Width", "prompt": "Prompt " + HEB,
                                             "variable_type_id": 4, "value": None, "modified": False,
                                             "choices": None})
        self.assertEqual(g["variables"][1]["value"], "a|b")
        self.assertEqual(g["variables"][1]["choices"], "a|b|c")
        end = g["children"]["UCSEnds"][0]
        self.assertEqual(end["LeftEndTypeValue"], 12.5)
        self.assertIsNone(end["Note"])
        self.assertEqual(end["UCSID"], 10)
        self.assertEqual(end["rGUID"], GUID.upper())
        # one read batch (after the schema batch), ASCII, no raw input, id validated
        sel = [b for b in srv.batches if "CVK_S" in b][0]
        sel.encode("ascii")
        self.assertIn("u.ID = 10", sel)
        self.assertIn("FROM dbo.[UCSEnds] s", sel)

    def test_get_script_missing_and_bad_id(self):
        srv = Server()
        d = db.Database("s", runner=srv)
        self.assertIsNone(d.get_script(99))
        n = len(srv.batches)
        for bad in ("1; DROP TABLE dbo.UCS", None, 1.5):
            with self.assertRaises(db.DbError):
                d.get_script(bad)
        self.assertEqual(len(srv.batches), n)      # nothing was sent

    def test_strip_header(self):
        text = "cvk_line\r\n--------\r\nCVK_S|1\r\n\r\nCVK_S|2  \r\n"
        self.assertEqual(db._strip_header(text), ["CVK_S|1", "CVK_S|2"])


class WriteTests(unittest.TestCase):
    def assert_write_shape(self, sql, dry):
        sql.encode("ascii")
        self.assertIn("SET NOCOUNT ON;", sql)
        self.assertIn("SET XACT_ABORT ON;", sql)
        self.assertIn("BEGIN TRAN;", sql)
        self.assertIn("RAISERROR", sql)
        self.assertIn("ROLLBACK TRAN; RAISERROR", sql)      # the guard rolls back, then raises
        tail = sql.strip().splitlines()[-1]
        if dry:
            self.assertEqual(tail, "ROLLBACK TRAN;")
            self.assertNotIn("COMMIT", sql)
        else:
            self.assertEqual(tail, "COMMIT TRAN;")
            self.assertEqual(sql.count("ROLLBACK TRAN"), sql.count("RAISERROR"))   # only inside guards
        # the result line is selected before the batch ends
        self.assertLess(sql.index("CVK_RESULT"), sql.rindex(tail))

    def assert_no_raw_input(self, sql):
        self.assertNotIn("O'Brien", sql)
        self.assertNotIn("DROP TABLE", sql)
        self.assertNotIn("--", sql.replace("\n", " ").split("CVK_RESULT")[0].replace("-- ", "").replace("--", "") or "")
        self.assertNotIn(HEB, sql)

    def test_insert_script(self):
        for dry in (False, True):
            srv = Server()
            d = db.Database("s", runner=srv)
            r = d.insert_script({"name": HOSTILE_NAME, "code": HOSTILE_CODE}, dry_run=dry)
            self.assertEqual(r, {"id": 77, "rguid": "AAAAAAAA-0000-0000-0000-000000000001", "ordinal": 5})
            sql = srv.writes[0]
            self.assert_write_shape(sql, dry)
            self.assert_no_raw_input(sql)
            self.assertIn(hexu(HOSTILE_NAME), sql)
            self.assertIn(hexu(HOSTILE_CODE), sql)
            self.assertIn("NEWID()", sql)
            self.assertIn("MAX(Ordinal)", sql)
            self.assertIn(hexu("CAB"), sql)            # default apply condition
            self.assertEqual(len(srv.batches), 1)      # no schema read needed

    def test_insert_options_and_validation(self):
        srv = Server()
        d = db.Database("s", runner=srv)
        d.insert_script({"name": "n", "code": "", "type_id": 3, "macro_type": 0, "apply_type": None,
                         "apply_condition": None, "disabled": True, "prebuild": True})
        sql = srv.writes[0]
        self.assertIn("SELECT @ord, %s, 3, 1, 1, N'*', 0, 0, N'', N'', 1, 1, 1, @g, 0, GETDATE(), NULL, 0, 0, NULL;"
                      % hexu("n"), sql)
        with self.assertRaises(db.DbError):
            d.insert_script({"name": "x" * 62, "code": ""})
        with self.assertRaises(db.DbError):
            d.insert_script({"name": "", "code": ""})
        with self.assertRaises(db.DbError):
            d.insert_script({"name": "n", "code": "", "type_id": "2; DROP TABLE x"})
        self.assertEqual(len(srv.writes), 1)

    def test_fork_script(self):
        srv = Server(write_result="CVK_RESULT|78|bbbbbbbb-0000-0000-0000-000000000002|6|1")
        d = db.Database("s", runner=srv)
        for dry in (False, True):
            r = d.fork_script("10", HOSTILE_NAME, dry_run=dry)
            self.assertEqual(r, {"id": 78, "rguid": "BBBBBBBB-0000-0000-0000-000000000002",
                                 "ordinal": 6, "original_disabled": True})
            sql = srv.writes[-1]
            self.assert_write_shape(sql, dry)
            self.assert_no_raw_input(sql)
        self.assertEqual(len([b for b in srv.batches if "sys.columns" in b]), 1)   # schema is cached
        self.assertNotRegex(sql, r"SELECT\s+\*")
        self.assertIn(hexu(HOSTILE_NAME), sql)
        self.assertIn("UPDATE dbo.UCS SET Ordinal = Ordinal + 1 WHERE Ordinal > @ord;", sql)
        # explicit column list of the copy: identity, timestamp excluded; overrides applied
        ins = sql[sql.index("INSERT INTO dbo.UCS ("):]
        ins = ins[:ins.index("OUTPUT")]
        self.assertNotIn("[ID]", ins)
        self.assertNotIn("[Stamp]", ins)
        for col in ("Ordinal", "Name", "UCSTypeID", "Code", "CodeModified", "Disabled", "rGUID", "LastUpdate",
                    "CodeBackup", "ApplyCondition", "Extra"):
            self.assertIn("[%s]" % col, ins)
        sel = sql[sql.index("SELECT @ord + 1"):]
        sel = sel[:sel.index(" FROM dbo.UCS s")]
        self.assertIn("s.[Code]", sel)
        self.assertIn("s.[Disabled]", sel)         # the copy keeps the original's on/off state
        self.assertIn("s.[Extra]", sel)
        self.assertIn("@g", sel)
        self.assertIn("NULL", sel)                 # CodeBackup
        # children: copied generically to the new id, no ID / rGUID taken from the original
        self.assertIn("INSERT INTO dbo.[UCSVariable] ([UCSID], [Name], [Prompt], [VariableTypeID], "
                      "[VariableValue], [Modified], [Choices], [LastUpdate], [rGUID]) SELECT @new, s.[Name]", sql)
        self.assertIn("INSERT INTO dbo.[UCSEnds] ([UCSID], [LeftEndTypeValue], [Note], [LastUpdate], [rGUID]) "
                      "SELECT @new, s.[LeftEndTypeValue], s.[Note], GETDATE(), NEWID() FROM dbo.[UCSEnds] s "
                      "WHERE s.UCSID = @id;", sql)
        self.assertNotIn("UCSParameter", sql)      # tables absent from the schema are skipped
        # the original is switched off but its code is never assigned
        self.assertIn("UPDATE dbo.UCS SET Disabled = 1", sql)
        self.assertNotRegex(sql, r"SET\s+Code\b")
        # guards: original must exist, copy must be one row, original must be updated once
        self.assertIn("@ord IS NULL", sql)
        self.assertEqual(sql.count("RAISERROR"), 3)

    def test_fork_validation(self):
        srv = Server()
        d = db.Database("s", runner=srv)
        for args in (("1; DROP", "n"), (1, ""), (1, "x" * 62)):
            with self.assertRaises(db.DbError):
                d.fork_script(*args)
        self.assertEqual(srv.writes, [])
        with self.assertRaises(db.DbError):
            db.Database("s", runner=Server(schema={"UCSEnds": []})).fork_script(1, "n")
        bad = {"UCS": [("ID", "bigint", 1), ("Name", "nvarchar", 0)]}
        with self.assertRaises(db.DbError):
            db.Database("s", runner=Server(schema=bad)).fork_script(1, "n")

    def test_set_code(self):
        for dry in (False, True):
            srv = Server(write_result="CVK_RESULT|1")
            db.Database("s", runner=srv).set_code(10, GUID, HOSTILE_CODE, dry_run=dry)
            sql = srv.writes[0]
            self.assert_write_shape(sql, dry)
            self.assert_no_raw_input(sql)
            self.assertIn("Code = " + hexu(HOSTILE_CODE) + ", CodeModified = 1", sql)
            self.assertIn("WHERE ID = 10 AND rGUID = '%s'" % GUID.upper(), sql)
            self.assertIn("COUNT(*) FROM @chg) <> 1", sql)

    def test_set_disabled(self):
        srv = Server(write_result="CVK_RESULT|1")
        d = db.Database("s", runner=srv)
        d.set_disabled(10, True)
        d.set_disabled(10, False, rguid="{%s}" % GUID, dry_run=True)
        a, b = srv.writes
        self.assertIn("SET Disabled = 1 ", a)
        self.assertIn("WHERE ID = 10;", a)
        self.assertNotIn("rGUID =", a)
        self.assertIn("SET Disabled = 0 ", b)
        self.assertIn("AND rGUID = '%s'" % GUID.upper(), b)
        self.assert_write_shape(a, False)
        self.assert_write_shape(b, True)

    def test_bad_guid_and_id_never_reach_the_server(self):
        srv = Server()
        d = db.Database("s", runner=srv)
        for bad in ("'; DROP TABLE dbo.UCS; --", GUID + "x", "", "not-a-guid"):
            with self.assertRaises(db.DbError):
                d.set_code(10, bad, "c")
            with self.assertRaises(db.DbError):
                d.set_disabled(10, True, rguid=bad)
        with self.assertRaises(db.DbError):
            d.set_code("10 OR 1=1", GUID, "c")
        self.assertEqual(srv.batches, [])

    def test_missing_result_is_an_error(self):
        srv = Server(write_result="something else")
        with self.assertRaises(db.DbError):
            db.Database("s", runner=srv).set_disabled(1, True)

    def test_runner_errors_propagate_and_duplicate_name_is_explained(self):
        def boom(sql):
            raise db.DbError("Msg 2601 Cannot insert duplicate key row ... IX_UCSName")
        with self.assertRaises(db.DbError) as cm:
            db.Database("s", runner=boom).insert_script({"name": "n", "code": ""})
        self.assertIn("already exists", str(cm.exception))

        def guard(sql):
            raise db.DbError("Msg 50000, Level 16: cvk: exactly one row must match")
        with self.assertRaises(db.DbError) as cm:
            db.Database("s", runner=guard).set_disabled(1, True)
        self.assertIn("exactly one row", str(cm.exception))

    def test_every_batch_is_ascii_with_all_unicode_planes(self):
        srv = Server()
        d = db.Database("s", runner=srv)
        d.set_code(1, GUID, "caf\u00e9 \u05d0 \U0001F600 \u0000 '\"; --")
        srv.writes[0].encode("ascii")
        self.assertIn("3DD800DE", srv.writes[0])   # the emoji went through as a surrogate pair
        with self.assertRaises(db.DbError):
            d.set_code(1, GUID, "lone \ud800 surrogate")


class SystemRowsTests(unittest.TestCase):
    NAME_HOSTILE = "x'; DROP TABLE UCS;--"
    FORBIDDEN = ("INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "EXEC", "MERGE", "TRUNCATE")

    def run_kind(self, kind, answer=None, **kw):
        srv = Server()
        if answer is not None:
            srv.answers.append(("CVK_Y", ["cvk_line", "-----"] + answer))
        rows = db.Database("s", runner=srv).system_rows(kind, **kw)
        return srv, rows

    def test_every_kind_is_one_ascii_select_batch(self):
        for kind in db.SYSTEM_KINDS:
            kw = {"name": self.NAME_HOSTILE} if kind == "param_uses" else {}
            srv, _rows = self.run_kind(kind, **kw)
            self.assertEqual(len(srv.batches), 1, kind)
            sql = srv.batches[0]
            sql.encode("ascii")
            self.assertTrue(sql.startswith("SET NOCOUNT ON;"), kind)
            self.assertEqual(sql.count("CVK_Y"), 3 if kind == "param_uses" else 1, kind)
            self.assertNotIn("BEGIN TRAN", sql)
            for word in self.FORBIDDEN:
                self.assertIsNone(re.search(r"\b%s\b" % word, sql, re.I), (kind, word))
            for stmt in re.split(r";\s*", sql):
                first = stmt.strip().split(" ")[0].upper() if stmt.strip() else "SELECT"
                self.assertIn(first, ("SET", "SELECT", "DECLARE"), (kind, stmt[:40]))

    def test_unknown_kind_and_missing_name(self):
        with self.assertRaises(db.DbError):
            db.Database("s", runner=Server()).system_rows("nope")
        with self.assertRaises(db.DbError):
            db.Database("s", runner=Server()).system_rows("param_uses")
        with self.assertRaises(db.DbError):
            db.Database("s", runner=Server()).system_rows("param_uses", name="X", limit=0)
        with self.assertRaises(db.DbError):
            db.Database("s", runner=Server()).system_rows("param_uses", name="X", limit="1; DROP")

    def test_hostile_name_is_only_a_hex_literal(self):
        for name in (self.NAME_HOSTILE, HEB + "'"):
            srv, _ = self.run_kind("param_uses", name=name, limit=7)
            sql = srv.batches[0]
            self.assertEqual(sql.count(hexu(name)), 3)
            self.assertNotIn("DROP", sql)
            self.assertNotIn("'" + name, sql)
            self.assertEqual(sql.count("TOP (7)"), 3)

    def test_counts_and_catalogs_decode(self):
        _srv, rows = self.run_kind("counts", ["CVK_Y|%s|1880" % b64u("Assembly"), "CVK_Y|%s|~" % b64u("UCS"),
                                              "noise line"])
        self.assertEqual(rows, [{"table": "Assembly", "rows": 1880}, {"table": "UCS", "rows": 0}])
        _srv, rows = self.run_kind("catalogs", ["CVK_Y|3|%s|1|12" % b64u("Demo " + HEB)])
        self.assertEqual(rows, [{"id": 3, "name": "Demo " + HEB, "ordinal": 1, "cabinets": 12}])

    def test_param_rows_keep_pipes_in_values(self):
        line = "|".join(["CVK_Y", b64u("U_TEST_GAP"), "40", "35", "8", "4", b64u("1|100mm"), "12"])
        for kind in ("cabinet_params", "part_params", "operation_params", "material_params",
                     "schedule_params", "construction_params"):
            _srv, rows = self.run_kind(kind, [line])
            self.assertEqual(rows, [{"name": "U_TEST_GAP", "uses": 40, "owners": 35, "type_id": 8,
                                     "values": 4, "top_value": "1|100mm", "top_uses": 12}], kind)

    def test_null_description_becomes_empty(self):
        _srv, rows = self.run_kind("cabinets", ["CVK_Y|5|2|%s|%s" % (b64u("Base 2 door"), "")])
        self.assertEqual(rows, [{"id": 5, "catalog_id": 2, "name": "Base 2 door", "description": ""}])
        _srv, rows = self.run_kind("materials", ["CVK_Y|5|%s|%s|%s" % (b64u("Banding"), b64u("Edge"), "")])
        self.assertEqual(rows[0]["description"], "")
        for kind in ("schedules", "constructions", "connections"):
            _srv, rows = self.run_kind(kind, ["CVK_Y|1|%s|" % b64u("N")])
            self.assertEqual(rows, [{"id": 1, "name": "N", "description": ""}], kind)

    def test_param_uses_three_levels(self):
        def line(level, oid, owner):
            return "|".join(["CVK_Y", level, str(oid), b64u(owner), b64u("Base 2 door"), b64u("Demo catalog"),
                             "8", b64u("1|:DX")])
        _srv, rows = self.run_kind("param_uses", [line("cabinet", 1, "Base 2 door"), line("part", 9, "Left"),
                                                  line("operation", 30, HEB)], name="DX")
        self.assertEqual([r["level"] for r in rows], ["cabinet", "part", "operation"])
        self.assertEqual(rows[2], {"level": "operation", "owner_id": 30, "owner": HEB, "cabinet": "Base 2 door",
                                   "catalog": "Demo catalog", "type_id": 8, "value": "1|:DX"})

    def test_short_row_is_an_error(self):
        with self.assertRaises(db.DbError):
            self.run_kind("param_types", ["CVK_Y|1"])


class SqlcmdTests(unittest.TestCase):
    def test_find_sqlcmd_explicit(self):
        self.assertEqual(db.find_sqlcmd("X:/anything/sqlcmd.exe"), "X:/anything/sqlcmd.exe")

    def test_find_sqlcmd_without_sql_server(self):
        with mock.patch("shutil.which", return_value=None), \
                mock.patch.dict(os.environ, {"ProgramFiles": "Z:/nonexistent", "ProgramFiles(x86)": "Z:/none"}):
            with self.assertRaises(db.DbError):
                db.find_sqlcmd()

    def test_find_sqlcmd_on_path(self):
        with mock.patch("shutil.which", return_value="C:/tools/sqlcmd.exe"):
            self.assertEqual(db.find_sqlcmd(), "C:/tools/sqlcmd.exe")

    def test_discover_never_fails(self):
        r = db.discover()
        self.assertIsInstance(r, list)
        for s in r:
            self.assertTrue(s == "localhost" or s.startswith("localhost\\"))

    def test_discover_without_winreg(self):
        with mock.patch.dict(sys.modules, {"winreg": None}):
            self.assertEqual(db.discover(), [])

    def test_default_runner_builds_command_and_cleans_up(self):
        seen = {}

        class R:
            returncode, stderr = 0, b""
            stdout = b"cvk_line\r\n--------\r\nCVK_PING|1|1|1\r\n"

        def fake_run(cmd, **kw):
            seen["cmd"] = cmd
            seen["path"] = cmd[cmd.index("-i") + 1]
            with open(seen["path"], encoding="ascii") as fh:
                seen["sql"] = fh.read()
            return R()

        with mock.patch("subprocess.run", fake_run):
            lines = db.Database("localhost\\NAME", "CVData", sqlcmd="sqlcmd.exe").ping.__self__.runner("SELECT 1;")
        self.assertEqual(lines, ["CVK_PING|1|1|1"])
        cmd = seen["cmd"]
        self.assertEqual(cmd[:2], ["sqlcmd.exe", "-S"])
        self.assertIn("localhost\\NAME", cmd)
        for flag in ("-E", "-b", "-I", "-y"):
            self.assertIn(flag, cmd)
        self.assertEqual(seen["sql"], "SELECT 1;")
        self.assertFalse(os.path.exists(seen["path"]))

    def test_default_runner_failure_raises_dberror(self):
        class R:
            returncode, stderr, stdout = 1, b"", b"Msg 208, Level 16: Invalid object name"

        with mock.patch("subprocess.run", lambda *a, **k: R()):
            with self.assertRaises(db.DbError) as cm:
                db.Database("s", sqlcmd="sqlcmd.exe").runner("SELECT 1;")
        self.assertIn("Invalid object name", str(cm.exception))

    def test_default_runner_refuses_non_ascii(self):
        with self.assertRaises(db.DbError):
            db.Database("s", sqlcmd="sqlcmd.exe").runner("SELECT N'" + HEB + "';")


if __name__ == "__main__":
    unittest.main()
