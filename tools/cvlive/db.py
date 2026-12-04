"""SQL Server access for the live tool, through sqlcmd (no driver needed).

Every batch sent to the server is plain ASCII:

* text leaves SQL as base64 of its UTF-16LE bytes and is decoded here;
* text goes in as a hex literal  CAST(0x... AS nvarchar(max))  of its UTF-16LE bytes;
* integers pass through int(), GUIDs through a regex, table and column names through a regex
  (and come from sys.columns, never from the caller).

Reads are single SELECT batches. Every write is ONE batch:
SET NOCOUNT ON; SET XACT_ABORT ON; BEGIN TRAN; ... guards ...; SELECT result; COMMIT (or ROLLBACK
when dry_run=True). A guard that fails does ROLLBACK and RAISERROR, so sqlcmd -b exits non-zero and
DbError is raised.

Result lines carry a tag so they can be told apart from headers and other output:
CVK_S (script row), CVK_V (variable row), CVK_C (child-table row), CVK_COL (schema), CVK_PING,
CVK_RESULT (outcome of a write).

Code hash: the SHA-256 of Code is computed by the server (HASHBYTES over the UTF-16LE bytes)
whenever it is safe (Code up to 8000 bytes, or SQL Server 2016 or newer); otherwise the server
sends the code itself and the hash is computed here. Either way the value is identical.
"""
import base64
import hashlib
import os
import re
import shutil
import subprocess
import tempfile

SEP = "|"
MAX_NAME = 61
CHILD_TABLES = ("UCSVariable", "UCSParameter", "UCSAssemblyClassMap", "UCSAssemblyTypeMap",
                "UCSConstructionMap", "UCSDoorMap", "UCSEnds", "UCSIJointLocation")
_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_GUID = re.compile(r"^\{?([0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12})\}?$")
_INT_TYPES = {"bigint", "int", "smallint", "tinyint"}


class DbError(Exception):
    pass


# ----------------------------------------------------------------------------- sqlcmd

def find_sqlcmd(explicit=None):
    """Path of sqlcmd: the explicit one, PATH, then the usual SQL Server tool folders."""
    if explicit:
        return explicit
    p = shutil.which("sqlcmd") or shutil.which("SQLCMD.EXE")
    if p:
        return p
    roots = []
    for var in ("ProgramFiles", "ProgramFiles(x86)"):
        base = os.environ.get(var)
        if base:
            roots.append(os.path.join(base, "Microsoft SQL Server", "Client SDK", "ODBC"))
            roots.append(os.path.join(base, "Microsoft SQL Server"))
    for root in roots:
        if not os.path.isdir(root):
            continue
        try:
            names = sorted(os.listdir(root), reverse=True)
        except OSError:
            continue
        for ver in names:
            cand = os.path.join(root, ver, "Tools", "Binn", "SQLCMD.EXE")
            if os.path.isfile(cand):
                return cand
    raise DbError("sqlcmd was not found: put it on PATH or pass its path")


def discover():
    """Instances installed on this machine as localhost\\NAME (default instance: localhost)."""
    try:
        import winreg
    except ImportError:
        return []
    found = []
    key_path = r"SOFTWARE\Microsoft\Microsoft SQL Server\Instance Names\SQL"
    for view in (getattr(winreg, "KEY_WOW64_64KEY", 0), getattr(winreg, "KEY_WOW64_32KEY", 0)):
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path, 0, winreg.KEY_READ | view)
        except OSError:
            continue
        try:
            i = 0
            while True:
                try:
                    name = winreg.EnumValue(key, i)[0]
                except OSError:
                    break
                i += 1
                cand = "localhost" if name.upper() == "MSSQLSERVER" else "localhost\\" + name
                if cand not in found:
                    found.append(cand)
        finally:
            winreg.CloseKey(key)
    return sorted(found)


def _strip_header(text):
    """Drop sqlcmd's header line and dashes line (-h and -y cannot be combined) and blank lines."""
    lines = text.splitlines()
    for k, ln in enumerate(lines):
        if ln and set(ln.replace(SEP, "").strip()) == {"-"}:
            lines = lines[k + 1:]
            break
    return [ln.strip() for ln in lines if ln.strip()]


def _sqlcmd_runner(server, database, sqlcmd=None):
    state = {"exe": sqlcmd}

    def run(sql_text):
        if state["exe"] is None:
            state["exe"] = find_sqlcmd()
        try:
            sql_text.encode("ascii")
        except UnicodeEncodeError:
            raise DbError("internal error: a batch with non-ASCII characters was about to be sent")
        with tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False, encoding="ascii", newline="\n") as tf:
            tf.write(sql_text)
            path = tf.name
        try:
            cmd = [state["exe"], "-S", server, "-E", "-d", database, "-y", "0", "-s", SEP, "-b", "-I",
                   "-l", "15", "-i", path]
            try:
                r = subprocess.run(cmd, capture_output=True, timeout=600)
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise DbError("sqlcmd could not run: %s" % exc)
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass
        out = r.stdout.decode("ascii", "replace")
        if r.returncode != 0:
            err = r.stderr.decode("utf-8", "replace")
            msg = " ".join((out + " " + err).split())[:600]
            raise DbError("sqlcmd failed (%d): %s" % (r.returncode, msg))
        return _strip_header(out)

    return run


# ----------------------------------------------------------------------------- literals

def _int(v, what="value"):
    if isinstance(v, bool):
        return str(int(v))
    if isinstance(v, float) and v != int(v):
        raise DbError("%s must be an integer" % what)
    try:
        return str(int(v))
    except (TypeError, ValueError):
        raise DbError("%s must be an integer" % what)


def _guid(v, what="rGUID"):
    m = _GUID.match(str(v).strip())
    if not m:
        raise DbError("%s is not a GUID" % what)
    return "'%s'" % m.group(1).upper()


def _text(s):
    """nvarchar literal as hex of UTF-16LE: pure ASCII, nothing to escape."""
    if s is None:
        return "NULL"
    if not isinstance(s, str):
        raise DbError("text value expected")
    try:
        raw = s.encode("utf-16-le")
    except UnicodeEncodeError:
        raise DbError("text holds a character that cannot be stored")
    if not raw:
        return "N''"
    return "CAST(0x%s AS nvarchar(max))" % raw.hex().upper()


def _b64dec(s):
    return base64.b64decode(s).decode("utf-16-le") if s else ""


# ----------------------------------------------------------------------------- read SQL builders
# A field is (key, kind, sql_expression[, convert_style]).
#   text      nvarchar, never NULL      -> 'base64'
#   textnull  nvarchar, NULL possible   -> '~' for NULL else 'x' + base64
#   scalar kinds go out as text with '~' for NULL: int (None), int0 (0), bool, guid, str

_B64 = "CAST('' AS XML).value('xs:base64Binary(sql:column(\"y.b_%s\"))','varchar(max)')"

# the server may hash Code itself when it is short, or when it is SQL Server 2016 or newer
_SHA_OK = ("(ISNULL(DATALENGTH(u.Code), 0) <= 8000 OR "
           "CAST(SERVERPROPERTY('ProductMajorVersion') AS int) >= 13)")
_SHA_EXPR = ("CASE WHEN %s THEN CONVERT(varchar(64), HASHBYTES('SHA2_256', "
             "CAST(ISNULL(u.Code, N'') AS varbinary(max))), 2) ELSE '' END" % _SHA_OK)

_UCS_FIELDS = [
    ("id", "int0", "u.ID"), ("ordinal", "int0", "u.Ordinal"), ("name", "text", "u.Name"),
    ("type_id", "int0", "u.UCSTypeID"), ("type", "text", "t.Name"),
    ("object_type_id", "int0", "u.UCSObjectTypeID"), ("object_guid", "guid", "u.ObjectGUID"),
    ("link_to_type_id", "int0", "u.UCSLinkToTypeID"), ("link_to_guid", "guid", "u.LinkToGUID"),
    ("assembly_name", "text", "u.AssemblyName"), ("part_material_id", "int0", "u.PartMaterialID"),
    ("part_display", "bool", "u.PartDisplay"), ("library_part", "text", "u.LibraryPart"),
    ("code_modified", "bool", "u.CodeModified"), ("disabled", "bool", "u.Disabled"),
    ("prebuild", "bool", "u.PreBuild"), ("rguid", "guid", "u.rGUID"),
    ("contributor_id", "int0", "u.ContributorID"), ("last_update", "str", "u.LastUpdate", 121),
    ("apply_type", "int", "u.ApplyType"), ("macro_type", "int0", "u.MacroType"),
    ("ucs_library", "bool", "u.UCSLibrary"), ("apply_condition", "textnull", "u.ApplyCondition"),
]
_LIST_EXTRA = [
    ("code_len", "int0", "ISNULL(DATALENGTH(u.Code), 0) / 2"),
    ("code_sha256", "str", _SHA_EXPR),
    ("_code_for_hash", "textnull", "CASE WHEN %s THEN NULL ELSE u.Code END" % _SHA_OK),
]
_VAR_FIELDS = [
    ("name", "text", "v.Name"), ("prompt", "textnull", "v.Prompt"),
    ("variable_type_id", "int0", "v.VariableTypeID"), ("value", "textnull", "v.VariableValue"),
    ("modified", "bool", "v.Modified"), ("choices", "textnull", "v.Choices"),
]
_FROM_UCS = "dbo.UCS u LEFT JOIN dbo.refUCSType t ON t.ID = u.UCSTypeID"


def _build_select(tag, fields, from_sql, where="", order=""):
    """One SELECT that returns each row as a single pipe separated, ASCII-only line."""
    ys, xs, parts = [], [], []
    for f in fields:
        key, kind, expr = f[0], f[1], f[2]
        style = (", %d" % f[3]) if len(f) > 3 else ""
        if kind in ("text", "textnull"):
            inner = "CONVERT(nvarchar(max), %s)" % expr
            if kind == "text":
                inner = "ISNULL(%s, N'')" % inner
            ys.append("CAST(%s AS varbinary(max)) AS b_%s" % (inner, key))
            xs.append("%s AS x_%s" % (_B64 % key, key))
            if kind == "text":
                parts.append("ISNULL(x.x_%s, '')" % key)
            else:
                parts.append("CASE WHEN y.b_%s IS NULL THEN '~' ELSE 'x' + ISNULL(x.x_%s, '') END" % (key, key))
        else:
            parts.append("ISNULL(CONVERT(varchar(max), %s%s), '~')" % (expr, style))
    sql = "SELECT CAST('%s' AS varchar(max))" % tag
    for p in parts:
        sql += " + '|' + " + p
    sql += " AS cvk_line FROM " + from_sql
    if ys:
        sql += " CROSS APPLY (SELECT " + ", ".join(ys) + ") y CROSS APPLY (SELECT " + ", ".join(xs) + ") x"
    if where:
        sql += " WHERE " + where
    if order:
        sql += " ORDER BY " + order
    return sql + ";"


def _decode_fields(fields, cells):
    out = {}
    for f, cell in zip(fields, cells):
        key, kind = f[0], f[1]
        if kind == "text":
            out[key] = _b64dec(cell)
        elif kind == "textnull":
            out[key] = None if cell in ("~", "") else _b64dec(cell[1:])
        elif kind == "int":
            out[key] = None if cell in ("~", "") else int(cell)
        elif kind == "int0":
            out[key] = 0 if cell in ("~", "") else int(cell)
        elif kind == "bool":
            out[key] = cell == "1"
        elif kind == "guid":
            out[key] = None if cell in ("~", "") else cell.upper()
        else:
            out[key] = "" if cell == "~" else cell
    return out


def _tagged(lines, tag):
    """Cells of every line that starts with tag; headers, dashes and noise are skipped."""
    pre = tag + SEP
    res = []
    for ln in lines:
        ln = ln.strip()
        if ln.startswith(pre):
            res.append(ln.split(SEP)[1:])
    return res


def _child_field(col, typ):
    expr = "s.[%s]" % col
    t = typ.lower()
    if t in _INT_TYPES or t in ("bit", "decimal", "numeric", "money", "smallmoney", "uniqueidentifier"):
        return (col, "str", expr)
    if t in ("float", "real"):
        return (col, "str", expr, 3)
    if t in ("datetime", "smalldatetime", "date", "datetime2", "datetimeoffset", "time"):
        return (col, "str", expr, 121)
    if t in ("binary", "varbinary", "image", "timestamp"):
        return (col, "str", expr, 1)
    return (col, "textnull", expr)


# ----------------------------------------------------------------------------- system inventory (read-only)
# One SELECT batch per kind, tagged CVK_Y. Only `name` (hex literal) and `limit` (int) come from the caller.

SYSTEM_KINDS = ("counts", "param_types", "catalogs", "cabinet_params", "part_params", "operation_params",
                "material_params", "schedule_params", "construction_params", "material_types",
                "cabinets", "materials", "schedules", "constructions", "connections", "param_uses")
SYSTEM_TAG = "CVK_Y"
COUNT_TABLES = ("Assembly", "AssemblyCatalog", "AssemblyParameter", "AssemblyPart", "AssemblyPartParameter",
                "AssemblyPartOperationParameter", "Material", "Schedule", "Construction", "Connection", "UCS")
# kind -> (parameter table, owner column)
_PARAM_TABLES = {
    "cabinet_params": ("AssemblyParameter", "AssemblyID"),
    "part_params": ("AssemblyPartParameter", "AssemblyPartID"),
    "operation_params": ("AssemblyPartOperationParameter", "AssemblyPartOperationID"),
    "material_params": ("MaterialParameter", "MaterialID"),
    "schedule_params": ("ScheduleParameter", "ScheduleID"),
    "construction_params": ("ConstructionParameter", "ConstructionID"),
}
_F_PARAM = [("name", "text", "a.pname"), ("uses", "int0", "a.uses"), ("owners", "int0", "a.owners"),
            ("type_id", "int0", "a.type_id"), ("values", "int0", "a.vals"),
            ("top_value", "text", "t.tv"), ("top_uses", "int0", "t.tu")]
_F_USE = [("level", "str", None), ("owner_id", "int0", None), ("owner", "text", None),
          ("cabinet", "text", "a.Name"), ("catalog", "text", "c.Name"),
          ("type_id", "int0", None), ("value", "text", None)]
# level -> (value table, owner id column, from clause after the limited parameter rows, owner name, cabinet link)
_USE_LEVELS = (
    ("cabinet", "AssemblyParameter", "AssemblyID",
     "LEFT JOIN dbo.Assembly a ON a.ID = p.AssemblyID", "a.Name"),
    ("part", "AssemblyPartParameter", "AssemblyPartID",
     "LEFT JOIN dbo.AssemblyPart o ON o.ID = p.AssemblyPartID LEFT JOIN dbo.Assembly a ON a.ID = o.AssemblyID",
     "o.Name"),
    ("operation", "AssemblyPartOperationParameter", "AssemblyPartOperationID",
     "LEFT JOIN dbo.AssemblyPartOperation o ON o.ID = p.AssemblyPartOperationID "
     "LEFT JOIN dbo.AssemblyPart ap ON ap.ID = o.AssemblyPartID LEFT JOIN dbo.Assembly a ON a.ID = ap.AssemblyID",
     "o.Name"),
)


def _system_query(kind, name, limit):
    """[(fields, select_sql)] for one system kind (usually one SELECT; param_uses has three)."""
    def one(fields, from_sql, where="", order=""):
        return _build_select(SYSTEM_TAG, fields, from_sql, where, order)

    if kind == "counts":
        names = ", ".join("N'%s'" % t for t in COUNT_TABLES)
        f = [("table", "text", "c.tname"), ("rows", "int0", "c.nrows")]
        src = ("(SELECT t.name AS tname, SUM(p.rows) AS nrows FROM sys.tables t "
               "JOIN sys.partitions p ON p.object_id = t.object_id AND p.index_id IN (0, 1) "
               "WHERE t.schema_id = SCHEMA_ID(N'dbo') AND t.name IN (%s) GROUP BY t.name) c" % names)
        return [(f, one(f, src, order="c.tname"))]
    if kind == "param_types":
        f = [("id", "int0", "r.ID"), ("name", "text", "r.Name")]
        return [(f, one(f, "dbo.refParameterType r", order="r.ID"))]
    if kind == "catalogs":
        f = [("id", "int0", "c.ID"), ("name", "text", "c.Name"), ("ordinal", "int0", "c.Ordinal"),
             ("cabinets", "int0", "k.n")]
        src = ("dbo.AssemblyCatalog c OUTER APPLY (SELECT COUNT(*) AS n FROM dbo.Assembly b "
               "WHERE b.AssemblyCatalogID = c.ID) k")
        return [(f, one(f, src, order="c.Ordinal, c.ID"))]
    if kind in _PARAM_TABLES:
        table, owner = _PARAM_TABLES[kind]
        src = ("(SELECT p.Name AS pname, COUNT(*) AS uses, COUNT(DISTINCT p.%s) AS owners, "
               "MIN(p.ParameterTypeID) AS type_id, COUNT(DISTINCT p.ParamValue) AS vals "
               "FROM dbo.%s p GROUP BY p.Name) a "
               "OUTER APPLY (SELECT TOP 1 LEFT(v.ParamValue, 80) AS tv, COUNT(*) AS tu FROM dbo.%s v "
               "WHERE v.Name = a.pname GROUP BY v.ParamValue ORDER BY COUNT(*) DESC, v.ParamValue) t"
               % (owner, table, table))
        return [(_F_PARAM, one(_F_PARAM, src, order="a.uses DESC, a.pname"))]
    if kind == "material_types":
        f = [("type", "text", "g.tname"), ("materials", "int0", "g.n")]
        src = ("(SELECT ISNULL(t.Name, N'') AS tname, COUNT(*) AS n FROM dbo.Material m "
               "LEFT JOIN dbo.refMaterialType t ON t.ID = m.MaterialTypeID WHERE m.Deleted = 0 "
               "GROUP BY t.Name) g")
        return [(f, one(f, src, order="g.n DESC, g.tname"))]
    if kind == "cabinets":
        f = [("id", "int0", "a.ID"), ("catalog_id", "int0", "a.AssemblyCatalogID"),
             ("name", "text", "a.Name"), ("description", "text", "a.Description")]
        return [(f, one(f, "dbo.Assembly a", order="a.AssemblyCatalogID, a.Name, a.ID"))]
    if kind == "materials":
        f = [("id", "int0", "m.ID"), ("type", "text", "t.Name"), ("name", "text", "m.Name"),
             ("description", "text", "m.Description")]
        src = "dbo.Material m LEFT JOIN dbo.refMaterialType t ON t.ID = m.MaterialTypeID"
        return [(f, one(f, src, where="m.Deleted = 0", order="t.Name, m.Name, m.ID"))]
    if kind == "schedules":
        f = [("id", "int0", "s.ID"), ("name", "text", "s.Name"), ("description", "text", "s.Description")]
        return [(f, one(f, "dbo.Schedule s", where="s.Deleted = 0", order="s.Name, s.ID"))]
    if kind in ("constructions", "connections"):
        table = "Construction" if kind == "constructions" else "Connection"
        f = [("id", "int0", "s.ID"), ("name", "text", "s.Name"), ("description", "text", "s.Description")]
        return [(f, one(f, "dbo.%s s" % table, order="s.Name, s.ID"))]
    if kind == "param_uses":
        if name is None or name == "":
            raise DbError("param_uses needs a parameter name")
        lit, top = _text(name), _int(limit, "limit")
        if int(top) < 1:
            raise DbError("limit must be at least 1")
        out = []
        for level, table, owner, joins, owner_name in _USE_LEVELS:
            f = [(k, kd, e) for (k, kd, e) in _F_USE]
            f[0] = ("level", "str", "'%s'" % level)
            f[1] = ("owner_id", "int0", "p.%s" % owner)
            f[2] = ("owner", "text", owner_name)
            f[5] = ("type_id", "int0", "p.ParameterTypeID")
            f[6] = ("value", "text", "LEFT(p.ParamValue, 200)")
            src = ("(SELECT TOP (%s) q.%s, q.ParameterTypeID, q.ParamValue, q.ID FROM dbo.%s q "
                   "WHERE q.Name = %s ORDER BY q.ID) p %s "
                   "LEFT JOIN dbo.AssemblyCatalog c ON c.ID = a.AssemblyCatalogID" % (top, owner, table, lit, joins))
            out.append((f, one(f, src, order="p.ID")))
        return out
    raise DbError("unknown system query: %s" % kind)


# ----------------------------------------------------------------------------- Database

class Database:
    def __init__(self, server, database="CVData", sqlcmd=None, runner=None):
        self.server = server
        self.database = database
        self.sqlcmd = sqlcmd
        self.runner = runner or _sqlcmd_runner(server, database, sqlcmd)
        self._schema = None

    # ---------------------------------------------------------------- plumbing
    def _run(self, sql):
        try:
            sql.encode("ascii")
        except UnicodeEncodeError:
            raise DbError("internal error: a batch with non-ASCII characters was about to be sent")
        return self.runner("SET NOCOUNT ON;\n" + sql + "\n")

    def _write(self, sql_body, dry_run):
        """Wrap a write body in its transaction, run it, return the CVK_RESULT cells."""
        end = "ROLLBACK TRAN;" if dry_run else "COMMIT TRAN;"
        batch = ("SET XACT_ABORT ON;\nBEGIN TRAN;\n" + sql_body + "\n" + end)
        try:
            lines = self._run(batch)
        except DbError as exc:
            if "IX_UCSName" in str(exc) or "duplicate key" in str(exc).lower():
                raise DbError("a script with this name already exists (names are unique): %s" % exc)
            raise
        res = _tagged(lines, "CVK_RESULT")
        if not res:
            raise DbError("the server returned no result for the write; nothing can be assumed")
        return res[0]

    @staticmethod
    def _guard(cond_sql, message):
        """Fail the whole batch (ROLLBACK first, then RAISERROR) when cond_sql is true."""
        assert "'" not in message
        return ("IF %s BEGIN ROLLBACK TRAN; RAISERROR(N'cvk: %s', 16, 1); RETURN; END;" % (cond_sql, message))

    def _columns(self):
        """{table: [(column, type, is_identity, is_computed)]} for UCS and its child tables (cached)."""
        if self._schema is None:
            names = ", ".join("N'%s'" % n for n in ("UCS",) + CHILD_TABLES)
            sql = ("SELECT 'CVK_COL|' + t.name + '|' + c.name + '|' + ty.name + '|' + "
                   "CONVERT(varchar(1), c.is_identity) + '|' + CONVERT(varchar(1), c.is_computed) AS cvk_line "
                   "FROM sys.tables t JOIN sys.columns c ON c.object_id = t.object_id "
                   "JOIN sys.types ty ON ty.user_type_id = c.user_type_id "
                   "WHERE t.schema_id = SCHEMA_ID(N'dbo') AND t.name IN (%s) "
                   "ORDER BY t.name, c.column_id;" % names)
            schema = {}
            for cells in _tagged(self._run(sql), "CVK_COL"):
                if len(cells) != 5:
                    continue
                tab, col, typ, ident, comp = cells
                schema.setdefault(tab, []).append((col, typ, ident == "1", comp == "1"))
            if "UCS" not in schema:
                raise DbError("table dbo.UCS was not found in database %s" % self.database)
            self._schema = schema
        return self._schema

    @staticmethod
    def _copyable(cols):
        """Columns that an INSERT ... SELECT may name: no identity, computed or timestamp columns."""
        return [(c, t) for (c, t, ident, comp) in cols if not ident and not comp
                and t.lower() not in ("timestamp", "rowversion")]

    # ---------------------------------------------------------------- reads
    def ping(self):
        sql = ("SELECT 'CVK_PING|' + CONVERT(varchar(20), COUNT(*)) + '|' + "
               "CONVERT(varchar(1), ISNULL(HAS_PERMS_BY_NAME(N'dbo.UCS', N'OBJECT', N'INSERT'), 0)) + '|' + "
               "CONVERT(varchar(1), ISNULL(HAS_PERMS_BY_NAME(N'dbo.UCS', N'OBJECT', N'UPDATE'), 0)) "
               "AS cvk_line FROM dbo.UCS;")
        res = _tagged(self._run(sql), "CVK_PING")
        if not res or len(res[0]) != 3:
            raise DbError("unexpected answer to the connection test")
        n, ins, upd = res[0]
        return {"server": self.server, "database": self.database, "scripts": int(n),
                "can_insert": ins == "1", "can_update": upd == "1"}

    def list_scripts(self):
        fields = _UCS_FIELDS + _LIST_EXTRA
        sql = _build_select("CVK_S", fields, _FROM_UCS, order="u.Ordinal, u.ID")
        rows = []
        for cells in _tagged(self._run(sql), "CVK_S"):
            if len(cells) != len(fields):
                raise DbError("unparsable script row (%d fields, expected %d)" % (len(cells), len(fields)))
            row = _decode_fields(fields, cells)
            row.pop("_code_for_hash")
            if not row["code_sha256"]:
                # long code on an old server: hash it here, from the same UTF-16LE bytes
                cell = cells[len(fields) - 1]
                raw = base64.b64decode(cell[1:]) if cell.startswith("x") else b""
                row["code_sha256"] = hashlib.sha256(raw).hexdigest().upper()
            row["code_sha256"] = row["code_sha256"].upper()
            rows.append(row)
        return rows

    def get_script(self, ucs_id):
        uid = _int(ucs_id, "script id")
        fields = _UCS_FIELDS + [("code", "text", "u.Code")]
        parts = [_build_select("CVK_S", fields, _FROM_UCS, where="u.ID = " + uid),
                 _build_select("CVK_V", _VAR_FIELDS, "dbo.UCSVariable v", where="v.UCSID = " + uid,
                               order="v.ID")]
        schema = self._columns()
        child_cols = {}
        for tab in CHILD_TABLES:
            if tab == "UCSVariable" or tab not in schema:
                continue
            cols = [(c, t) for (c, t, _i, _c) in schema[tab] if _IDENT.match(c)]
            if not any(c == "UCSID" for c, _t in cols):
                continue
            child_cols[tab] = cols
            flds = [_child_field(c, t) for c, t in cols]
            # name each cell:  col:value  (the column name is part of the line)
            ys, xs, exprs = [], [], []
            for f in flds:
                key, kind, expr = f[0], f[1], f[2]
                style = (", %d" % f[3]) if len(f) > 3 else ""
                if kind == "textnull":
                    ys.append("CAST(CONVERT(nvarchar(max), %s) AS varbinary(max)) AS b_%s" % (expr, key))
                    xs.append("%s AS x_%s" % (_B64 % key, key))
                    exprs.append("'%s:' + CASE WHEN y.b_%s IS NULL THEN '~' ELSE 'x' + ISNULL(x.x_%s, '') END"
                                 % (key, key, key))
                else:
                    exprs.append("'%s:' + ISNULL(CONVERT(varchar(max), %s%s), '~')" % (key, expr, style))
            sql = "SELECT CAST('CVK_C|%s' AS varchar(max))" % tab
            for e in exprs:
                sql += " + '|' + " + e
            sql += " AS cvk_line FROM dbo.[%s] s" % tab
            if ys:
                sql += " CROSS APPLY (SELECT " + ", ".join(ys) + ") y CROSS APPLY (SELECT " + ", ".join(xs) + ") x"
            sql += " WHERE s.UCSID = %s ORDER BY s.ID;" % uid if any(c == "ID" for c, _t in cols) \
                else " WHERE s.UCSID = %s;" % uid
            parts.append(sql)
        lines = self._run("\n".join(parts))
        srows = _tagged(lines, "CVK_S")
        if not srows:
            return None
        if len(srows[0]) != len(fields):
            raise DbError("unparsable script row")
        row = _decode_fields(fields, srows[0])
        if row["macro_type"] not in (0, 1):
            row["macro_type"] = 1 if row["macro_type"] else 0
        row["variables"] = []
        for cells in _tagged(lines, "CVK_V"):
            if len(cells) == len(_VAR_FIELDS):
                row["variables"].append(_decode_fields(_VAR_FIELDS, cells))
        row["children"] = {}
        for cells in _tagged(lines, "CVK_C"):
            tab, rest = cells[0], cells[1:]
            types = dict(child_cols.get(tab, []))
            rec = {}
            for cell in rest:
                col, _, val = cell.partition(":")
                typ = types.get(col, "").lower()
                if val == "~":
                    rec[col] = None
                elif val.startswith("x"):
                    rec[col] = _b64dec(val[1:])
                elif typ in _INT_TYPES:
                    rec[col] = int(val)
                elif typ == "bit":
                    rec[col] = val == "1"
                elif typ in ("float", "real"):
                    rec[col] = float(val)
                elif typ == "uniqueidentifier":
                    rec[col] = val.upper()
                else:
                    rec[col] = val
            row["children"].setdefault(tab, []).append(rec)
        return row

    def system_rows(self, kind, name=None, limit=200):
        """Rows of one read-only system query; kind is one of SYSTEM_KINDS. Returns a list of dicts.

        Parameter and name lists describe the catalogs, materials, schedules and constructions;
        param_uses (needs name) says where one parameter name is stored, at most `limit` rows per level.
        """
        if kind not in SYSTEM_KINDS:
            raise DbError("unknown system query: %s" % (kind,))
        parts = _system_query(kind, name, limit)
        lines = self._run("\n".join(sql for _f, sql in parts))
        rows = []
        for cells in _tagged(lines, SYSTEM_TAG):
            for fields, _sql in parts:
                # the three param_uses SELECTs tell themselves apart by their first cell
                if kind == "param_uses" and cells[:1] != [fields[0][2].strip("'")]:
                    continue
                if len(cells) != len(fields):
                    raise DbError("unparsable %s row (%d fields, expected %d)" % (kind, len(cells), len(fields)))
                rows.append(_decode_fields(fields, cells))
                break
            else:
                raise DbError("unparsable %s row" % kind)
        return rows

    def fingerprint(self):
        return {r["id"]: {"ordinal": r["ordinal"], "disabled": r["disabled"], "name": r["name"],
                          "code_sha256": r["code_sha256"]} for r in self.list_scripts()}

    # ---------------------------------------------------------------- writes
    @staticmethod
    def _result(cells, n):
        if len(cells) < n:
            raise DbError("unexpected write result")
        return cells

    def insert_script(self, row, dry_run=False):
        name = row.get("name")
        if not name or len(name) > MAX_NAME:
            raise DbError("name must be 1..%d characters" % MAX_NAME)
        code = row.get("code", "")
        type_id = _int(row.get("type_id", 2), "type_id")
        macro = _int(row.get("macro_type", 1), "macro_type")
        apply_type = "NULL" if row.get("apply_type", 1) is None else _int(row.get("apply_type", 1), "apply_type")
        cond = row.get("apply_condition", "CAB")
        disabled = "1" if row.get("disabled", False) else "0"
        prebuild = "1" if row.get("prebuild", False) else "0"
        body = "\n".join([
            "DECLARE @ord int, @g uniqueidentifier = NEWID(), @new bigint;",
            "DECLARE @ins TABLE (id bigint);",
            "SELECT @ord = ISNULL(MAX(Ordinal), 0) + 1 FROM dbo.UCS WITH (UPDLOCK, HOLDLOCK);",
            "INSERT INTO dbo.UCS (Ordinal, Name, UCSTypeID, UCSObjectTypeID, UCSLinkToTypeID, AssemblyName, "
            "PartMaterialID, PartDisplay, LibraryPart, Code, CodeModified, Disabled, PreBuild, rGUID, "
            "ContributorID, LastUpdate, ApplyType, MacroType, UCSLibrary, ApplyCondition)",
            "OUTPUT inserted.ID INTO @ins (id)",
            "SELECT @ord, %s, %s, 1, 1, N'*', 0, 0, N'', %s, 1, %s, %s, @g, 0, GETDATE(), %s, %s, 0, %s;"
            % (_text(name), type_id, _text(code if code is not None else ""), disabled, prebuild,
               apply_type, macro, _text(cond)),
            self._guard("(SELECT COUNT(*) FROM @ins) <> 1", "insert did not create exactly one row"),
            "SELECT @new = id FROM @ins;",
            "SELECT 'CVK_RESULT|' + CONVERT(varchar(20), @new) + '|' + CONVERT(varchar(36), @g) + '|' + "
            "CONVERT(varchar(10), @ord) AS cvk_line;",
        ])
        cells = self._result(self._write(body, dry_run), 3)
        return {"id": int(cells[0]), "rguid": cells[1].upper(), "ordinal": int(cells[2])}

    def fork_script(self, ucs_id, new_name, dry_run=False):
        uid = _int(ucs_id, "script id")
        if not new_name or len(new_name) > MAX_NAME:
            raise DbError("name must be 1..%d characters" % MAX_NAME)
        schema = self._columns()
        # the copy: every column of the original, named explicitly (no SELECT *)
        override = {"Ordinal": "@ord + 1", "Name": _text(new_name), "rGUID": "@g",
                    "CodeBackup": "NULL", "LastUpdate": "GETDATE()"}
        cols = [c for c, _t in self._copyable(schema["UCS"]) if _IDENT.match(c) and c != "ID"]
        for need in ("Ordinal", "Name", "rGUID", "Code", "Disabled"):
            if need not in cols:
                raise DbError("dbo.UCS has no column %s; the layout is not the one this tool knows" % need)
        ins = ", ".join("[%s]" % c for c in cols)
        sel = ", ".join(override.get(c, "s.[%s]" % c) for c in cols)
        lines = [
            "DECLARE @id bigint = %s, @ord int, @dis bit, @new bigint, @g uniqueidentifier = NEWID();" % uid,
            "DECLARE @ins TABLE (id bigint);",
            "DECLARE @chg TABLE (id bigint);",
            "SELECT @ord = Ordinal, @dis = Disabled FROM dbo.UCS WITH (UPDLOCK, HOLDLOCK) WHERE ID = @id;",
            self._guard("@ord IS NULL", "original row not found"),
            "UPDATE dbo.UCS SET Ordinal = Ordinal + 1 WHERE Ordinal > @ord;",
            "INSERT INTO dbo.UCS (%s)" % ins,
            "OUTPUT inserted.ID INTO @ins (id)",
            "SELECT %s FROM dbo.UCS s WHERE s.ID = @id;" % sel,
            self._guard("(SELECT COUNT(*) FROM @ins) <> 1", "copy did not create exactly one row"),
            "SELECT @new = id FROM @ins;",
        ]
        # child tables: the same generic rule for each (everything but ID, UCSID, LastUpdate, rGUID)
        for tab in CHILD_TABLES:
            if tab not in schema or not _IDENT.match(tab):
                continue
            ccols = [c for c, _t in self._copyable(schema[tab]) if _IDENT.match(c) and c != "ID"]
            if "UCSID" not in ccols:
                continue
            cover = {"UCSID": "@new", "rGUID": "NEWID()", "LastUpdate": "GETDATE()"}
            lines.append("INSERT INTO dbo.[%s] (%s) SELECT %s FROM dbo.[%s] s WHERE s.UCSID = @id;" % (
                tab, ", ".join("[%s]" % c for c in ccols),
                ", ".join(cover.get(c, "s.[%s]" % c) for c in ccols), tab))
        lines += [
            "UPDATE dbo.UCS SET Disabled = 1 OUTPUT inserted.ID INTO @chg (id) WHERE ID = @id;",
            self._guard("(SELECT COUNT(*) FROM @chg) <> 1", "the original could not be switched off"),
            "SELECT 'CVK_RESULT|' + CONVERT(varchar(20), @new) + '|' + CONVERT(varchar(36), @g) + '|' + "
            "CONVERT(varchar(10), @ord + 1) + '|' + CONVERT(varchar(1), @dis) AS cvk_line;",
        ]
        cells = self._result(self._write("\n".join(lines), dry_run), 4)
        return {"id": int(cells[0]), "rguid": cells[1].upper(), "ordinal": int(cells[2]),
                "original_disabled": cells[3] == "1"}

    def _update_one(self, ucs_id, rguid, set_sql, dry_run):
        uid = _int(ucs_id, "script id")
        where = "ID = %s" % uid
        if rguid is not None:
            where += " AND rGUID = %s" % _guid(rguid)
        body = "\n".join([
            "DECLARE @chg TABLE (id bigint);",
            "UPDATE dbo.UCS SET %s OUTPUT inserted.ID INTO @chg (id) WHERE %s;" % (set_sql, where),
            self._guard("(SELECT COUNT(*) FROM @chg) <> 1", "exactly one row must match (id and rGUID)"),
            "SELECT 'CVK_RESULT|1' AS cvk_line;",
        ])
        self._write(body, dry_run)

    def set_code(self, ucs_id, rguid, code, dry_run=False):
        self._update_one(ucs_id, rguid, "Code = %s, CodeModified = 1" % _text(code if code is not None else ""),
                         dry_run)

    def set_disabled(self, ucs_id, disabled, rguid=None, dry_run=False):
        self._update_one(ucs_id, rguid, "Disabled = %d" % (1 if disabled else 0), dry_run)
