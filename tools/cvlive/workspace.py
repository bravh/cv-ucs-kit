"""The live tool's working folder on the user's own machine.

Nothing in it ships with the kit: connection settings, the ledger of rows the tool created,
backups of every row it touched, exported scripts, probe files and job dumps.

Default location: ~/.cv-ucs-kit/live (the user's profile folder), overridden by --work DIR or
the environment variable CVUCS_LIVE_DIR.

It is deliberately NOT under AppData. Measured: when the tool runs inside a packaged Windows
app, files written under AppData land in that app's private copy, and Cabinet Vision, which
must read the probe's switch file and write its report, sees a folder without them.
"""
import datetime
import json
import os
from pathlib import Path

LEDGER_VERSION = 1


def default_root():
    env = os.environ.get("CVUCS_LIVE_DIR")
    if env:
        return Path(env)
    return Path.home() / ".cv-ucs-kit" / "live"


def redirect_risk(path):
    """True when `path` lies under AppData, where a packaged app's writes may be redirected."""
    try:
        p = str(Path(path).resolve()).lower()
    except OSError:
        p = str(path).lower()
    for var in ("LOCALAPPDATA", "APPDATA"):
        base = os.environ.get(var)
        if base and p.startswith(str(Path(base)).lower().rstrip("\\/") + os.sep):
            temp = os.environ.get("TEMP") or ""
            if temp and p.startswith(str(Path(temp)).lower()):
                continue                      # the temp folder was seen to be shared
            return True
    return False


def utc_stamp():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


class Workspace:
    def __init__(self, root=None):
        self.root = Path(root) if root else default_root()
        self.backup_dir = self.root / "backup"
        self.scripts_dir = self.root / "scripts"
        self.dumps_dir = self.root / "dumps"
        self.probe_dir = self.root / "probe"
        self.switch_path = self.probe_dir / "armed.txt"   # exists and not expired = probe may run
        self.dump_path = self.probe_dir / "dump.txt"      # the probe (re)writes its report here
        self.config_path = self.root / "config.json"
        self.ledger_path = self.root / "ledger.json"

    # ------------------------------------------------------------------ files
    def ensure(self):
        for d in (self.root, self.backup_dir, self.scripts_dir, self.dumps_dir, self.probe_dir):
            d.mkdir(parents=True, exist_ok=True)
        return self

    @staticmethod
    def load_json(path, default):
        try:
            with open(path, encoding="utf-8") as fh:
                return json.load(fh)
        except FileNotFoundError:
            return default

    @staticmethod
    def save_json(path, obj):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(obj, fh, ensure_ascii=False, indent=1)
            fh.write("\n")
        os.replace(tmp, path)

    # ------------------------------------------------------------------ config
    def config(self):
        """{"server": str, "database": str} or {} when `connect` has not been run."""
        return self.load_json(self.config_path, {})

    def save_config(self, cfg):
        self.save_json(self.config_path, cfg)

    # ------------------------------------------------------------------ ledger
    def ledger(self):
        """{"version": 1, "created": [entry, ...], "baseline": {"<id>": {"sha": str, "name": str}}}

        entry = {"id": int, "rguid": str, "name": str, "kind": "probe" | "copy" | "new",
                 "of": int | None,                  # the original a copy was made from
                 "original_disabled": bool | None,  # the original's on/off state before the fork
                 "created": str, "status": str}     # status: "on" | "off"
        """
        led = self.load_json(self.ledger_path, None)
        if led is None:
            led = {"version": LEDGER_VERSION, "created": [], "baseline": {}}
        led.setdefault("created", [])
        led.setdefault("baseline", {})
        return led

    def save_ledger(self, ledger):
        self.save_json(self.ledger_path, ledger)

    def created(self, ucs_id):
        """The ledger entry of a row this tool created, or None (= the row is an original)."""
        for e in self.ledger()["created"]:
            if int(e["id"]) == int(ucs_id):
                return e
        return None

    def add_created(self, entry):
        led = self.ledger()
        led["created"] = [e for e in led["created"] if int(e["id"]) != int(entry["id"])] + [entry]
        self.save_ledger(led)

    def update_created(self, ucs_id, **changes):
        led = self.ledger()
        for e in led["created"]:
            if int(e["id"]) == int(ucs_id):
                e.update(changes)
        self.save_ledger(led)

    # ------------------------------------------------------------------ backups
    def backup(self, row, reason):
        """Save a full script row (as returned by Database.get_script) before it is touched."""
        self.ensure()
        path = self.backup_dir / ("%s_%s_%s.json" % (utc_stamp(), row.get("id"), reason))
        n = 1
        while path.exists():
            n += 1
            path = self.backup_dir / ("%s_%s_%s_%d.json" % (utc_stamp(), row.get("id"), reason, n))
        self.save_json(path, row)
        return path
