"""Check that nothing shop-specific reached the files that ship.

Collects the names one shop defined for itself (identifiers its scripts create,
its exported parameter names, the manual deny list, words from job file names),
removes everything the kit documents, and searches the shipped folders for what
is left. Also reports any Hebrew text and any absolute user path.

    python authoring/check_leaks.py [--corpus authoring/corpus] [--jobs DIR ...]

Exit code 0 = clean, 1 = findings. Needs the git-ignored authoring corpus.
"""
import argparse
import json
import re
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
SHIPPED = ["SKILL.md", "README.md", "AGENTS.md", "GEMINI.md", "LICENSE", "reference", "data",
           "examples", "tools", "tests", ".github", ".cursor", ".claude-plugin"]
SKIP_DIRS = {"__pycache__", "fixtures"}
TEXT_EXT = {".md", ".json", ".py", ".ucs", ".mdc", ".txt", ""}

RE_ASSIGN = re.compile(r"^\s*(?:public\s+)?([:@\w.{}]+?)\s*(?:<\w+>)?\s*:?=(?!=)", re.I | re.M)
RE_SETPAR = re.compile(r"(?:SetParameter|GetParameterValue)\(\s*([\"'])([^\"']+)\1", re.I)
RE_NAMEVAL = re.compile(r"name\s*=\s*([\"'])([^\"'\n]+)\1", re.I)
RE_WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
RE_HEBREW = re.compile(r"[֐-׿]")
RE_USERPATH = re.compile(r"[A-Za-z]:\\Users\\|OneDrive|localhost\\\\?CV\d\d", re.I)


# Wording the owner does not want in the published kit: how facts were obtained is described
# as "[analysis]: worked out by studying real job files", never with these words. The
# patterns are built from pieces so that this file does not contain them either.
RE_AVOID = re.compile("|".join(["de" + "compil", "reverse.?" + "engineer", "dis" + "assembl"]), re.I)


def read(path):
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "utf-16", "cp1255", "latin-1"):
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, UnicodeError):
            continue
    return ""


def shop_names(corpus):
    names = set()
    for sub in ("db", "pkg"):
        for f in (corpus / sub).glob("*.ucs"):
            text = read(f)
            for m in RE_ASSIGN.finditer(text):
                seg = re.split(r"[:.@]", m.group(1))[-1]
                if seg and "{" not in seg and "}" not in seg:
                    names.add(seg)
            for rx in (RE_SETPAR, RE_NAMEVAL):
                for m in rx.finditer(text):
                    if re.fullmatch(r"[\w$]+", m.group(2)):
                        names.add(m.group(2))
    deny = corpus / "shop_denylist.txt"
    if deny.exists():
        for line in deny.read_text(encoding="utf-8-sig").splitlines():
            line = line.split("#")[0].strip().rstrip("*")
            if line:
                names.add(line)
    return {n.lower() for n in names if len(n) >= 4}


def documented():
    known = set()
    data = KIT / "data"
    for fn in ("system_parameters.json", "material_parameters.json"):
        for it in json.loads((data / fn).read_text(encoding="utf-8"))["items"]:
            known.add(it["name"])
            known.update(it.get("aliases", []))
    for it in json.loads((data / "part_names.json").read_text(encoding="utf-8"))["items"]:
        known.add(it["code"])
    # every identifier-like word of the help-derived language and API indexes
    for fn in ("ucs_m.json", "js_api.json", "enums.json"):
        known.update(RE_WORD.findall((data / fn).read_text(encoding="utf-8")))
    known.update(json.loads((data / "tree.json").read_text(encoding="utf-8"))["nodes"])
    return {k.replace(" ", "").lower() for k in known}


def job_words(dirs):
    words = set()
    for d in dirs:
        for f in Path(d).rglob("*.cvj"):
            for w in re.findall(r"[A-Za-z]{4,}", f.stem):
                words.add(w.lower())
    return words


def shipped_files():
    for name in SHIPPED:
        p = KIT / name
        if p.is_file():
            yield p
        elif p.is_dir():
            for f in p.rglob("*"):
                if f.is_file() and f.suffix.lower() in TEXT_EXT \
                        and not (set(f.relative_to(KIT).parts) & SKIP_DIRS):
                    yield f


COMMON = set("""name value type list text note style desc width height depth length left right
top bottom back front door drawer shelf side part parts hole route dado count index offset
total result this that true false none null test demo example sample angle radius color
material thickness position start stop first last next prev size step flag mode temp item
items qty quantity number num hinge pull handle panel base wall tall room cabinet face case
edge band gap inset reveal open close delete create public found done same line arc hardware
opening rail stile frame drop rise shape point origin center direction tool diameter comment
assembly interior exterior label price weight order class kind group level parent child
edit export original rebuild textures ancestor language soffit touch shift""".split())

# Names from working scripts that were reviewed by eye and are generic or belong to the
# program itself (object properties, operation names from the help), not to one shop.
REVIEWED = set("""holed extrad tool_pid facewp rcut f_band b_band l_band r_band libpart
lfvbore _offset interior2 interior3 interior4""".split())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--corpus", default=str(KIT / "authoring" / "corpus"))
    ap.add_argument("--jobs", action="append", default=[], help="folder of .cvj job files (names only)")
    ap.add_argument("--show", type=int, default=60)
    a = ap.parse_args(argv)
    corpus = Path(a.corpus)
    if not (corpus / "db").exists():
        print("authoring corpus not found: nothing to compare against")
        return 2
    doc = documented()
    shop = shop_names(corpus) - doc - COMMON - REVIEWED
    shop = {s for s in shop if not s.startswith("u_")}        # U_ names are the kit's own examples
    jobs = job_words(a.jobs) - doc - COMMON
    findings = []
    for f in shipped_files():
        text = read(f)
        rel = f.relative_to(KIT).as_posix()
        # tests carry short generic Hebrew strings on purpose (encoding pass-through)
        if not rel.startswith("tests/"):
            for no, line in enumerate(text.splitlines(), 1):
                if RE_HEBREW.search(line):
                    findings.append((rel, "hebrew text", "line %d" % no))
                    break
        m = RE_USERPATH.search(text)
        if m and not rel.startswith("tests/"):
            findings.append((rel, "machine path", m.group(0)))
        m = RE_AVOID.search(text)
        if m:
            findings.append((rel, "wording", m.group(0).lower()))
        words = {w.lower() for w in RE_WORD.findall(text)}
        for hit in sorted(words & shop):
            findings.append((rel, "shop name", hit))
        for hit in sorted(words & jobs):
            findings.append((rel, "job-file word", hit))
    for f in sorted((KIT / "authoring").glob("*.py")):          # the generators are published too
        m = RE_AVOID.search(read(f))
        if m:
            findings.append((f.relative_to(KIT).as_posix(), "wording", m.group(0).lower()))
    print("shop names checked: %d; job words: %d; files: %d"
          % (len(shop), len(jobs), sum(1 for _ in shipped_files())))
    by = {}
    for rel, kind, hit in findings:
        by.setdefault((kind, hit), []).append(rel)
    for (kind, hit), files in sorted(by.items())[:a.show]:
        print("  %-14s %-24s %s" % (kind, hit, ", ".join(sorted(set(files))[:4])))
    if len(by) > a.show:
        print("  ... %d more" % (len(by) - a.show))
    print("findings: %d" % len(by))
    return 1 if by else 0


if __name__ == "__main__":
    sys.exit(main())
