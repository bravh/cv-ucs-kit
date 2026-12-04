"""Cabinet Vision's own working copies of UCS:JS scripts.

Measured on a Cabinet Vision 2026 system: after a UCS:JS script was opened in the script editor,
the program had written a working copy of it to

    <ProgramData>/Hexagon/CABINET VISION/<version>/Temp/UCSJS/fn<name>.js

(UTF-8 with a byte order mark; the code wrapped in `function fn<name>() { ... }`; every
character of the name that is not a letter, a digit or `_` written as `_`). The file stays
there. The next time that script is opened, the program compares the file with the row in the
database, and when they differ it asks the user whether to restore "the old script". Answering
yes puts the FILE's text back into the row.

So a row whose code this tool has just written is followed by a stale working copy, the user is
asked that question, and a yes undoes the tool's write. After every code write the tool
therefore moves the stale working copy into its own backup folder. Nothing is deleted, and with
no working copy the program opened the script without asking (also measured).

The folders are found once, by `connect`, and kept in the working folder's settings. A working
folder that was never connected (every test) touches nothing.
"""
import glob
import os
import re
import shutil
from pathlib import Path

from .workspace import utc_stamp

CONFIG_KEY = "draft_dirs"


def find_dirs():
    """The UCSJS working-copy folders of the Cabinet Vision versions installed on this machine."""
    base = os.environ.get("ProgramData") or os.environ.get("PROGRAMDATA")
    if not base:
        return []
    pattern = os.path.join(base, "Hexagon", "CABINET VISION", "*", "Temp")
    return sorted(os.path.join(p, "UCSJS") for p in glob.glob(pattern) if os.path.isdir(p))


def file_names(script_name):
    """Possible file names of the working copy of the script called `script_name`."""
    name = script_name or ""
    plain = "fn" + re.sub(r"[^A-Za-z0-9_]", "_", name) + ".js"            # seen for an ASCII name
    wide = "fn" + "".join(c if (c.isalnum() or c == "_") else "_" for c in name) + ".js"
    return [plain] if plain == wide else [plain, wide]


def _body(text):
    """The script text inside the `function fnNAME() { ... }` wrapper, or None."""
    m = re.match(r"\s*function\s+\w+\s*\(\s*\)\s*\{(.*)\}\s*$", text, re.S)
    return m.group(1) if m else None


def set_aside(ws, script_name, code=None, dry_run=False):
    """Move stale working copies of one script into the tool's backup folder.

    `code` is what the row holds now: a working copy with the same text is left alone.
    Returns a list of {"file", "action"}; action is "in step", "moved to <path>",
    "would move" (dry run) or "could not move: <why>".
    """
    out = []
    for folder in ws.config().get(CONFIG_KEY) or []:
        for fname in file_names(script_name):
            path = Path(folder) / fname
            if not path.is_file():
                continue
            entry = {"file": str(path)}
            try:
                body = _body(path.read_text(encoding="utf-8-sig", errors="replace"))
            except OSError as e:
                entry["action"] = "could not read: %s" % e
                out.append(entry)
                continue
            if code is not None and body is not None and body.strip() == code.strip():
                entry["action"] = "in step"
            elif dry_run:
                entry["action"] = "would move"
            else:
                ws.ensure()
                target = Path(ws.backup_dir) / ("%s_draft_%s" % (utc_stamp(), fname))
                n = 1
                while target.exists():
                    n += 1
                    target = Path(ws.backup_dir) / ("%s_draft_%d_%s" % (utc_stamp(), n, fname))
                try:
                    shutil.move(str(path), str(target))
                    entry["action"] = "moved to %s" % target
                except OSError as e:
                    entry["action"] = "could not move: %s" % e
            out.append(entry)
    return out


def note(results):
    """One sentence for the user when a working copy could not be put aside, else None."""
    if any(r["action"].startswith("could not") for r in results):
        return ("Cabinet Vision still holds an older working copy of this script. If it asks whether "
                "to restore the old script, answer No.")
    return None
