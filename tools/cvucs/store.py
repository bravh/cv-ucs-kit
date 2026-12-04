"""Reads the kit's JSON data. Folders resolve from this file, never from the cwd."""
import json
import os
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parent.parent.parent


def data_dir():
    """data/ folder; env CVUCS_DATA_DIR overrides it (tests only)."""
    env = os.environ.get("CVUCS_DATA_DIR")
    return Path(env) if env else KIT_ROOT / "data"


def examples_dir():
    """examples/ folder; env CVUCS_EXAMPLES_DIR overrides it (tests only)."""
    env = os.environ.get("CVUCS_EXAMPLES_DIR")
    return Path(env) if env else KIT_ROOT / "examples"


def load(name):
    """Return the parsed data/<name>.json. Raises FileNotFoundError naming the file."""
    path = data_dir() / (name + ".json")
    try:
        with open(path, "r", encoding="utf-8-sig") as fh:
            return json.load(fh)
    except FileNotFoundError:
        raise FileNotFoundError("data file not found: %s" % path)
    except ValueError as exc:
        raise ValueError("data file is not valid JSON: %s (%s)" % (path, exc))


def load_optional(name):
    """Like load(), but a missing file gives {}."""
    try:
        return load(name)
    except FileNotFoundError:
        return {}
