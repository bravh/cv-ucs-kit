"""Ranking search: exact > prefix > whole word in name > substring in name >
substring in any field > fuzzy."""
import difflib
import re

_WORD = re.compile(r"[a-z0-9]+")
FUZZY_CUTOFF = 0.75


def _vals(item, key):
    v = item.get(key, "")
    if isinstance(v, (list, tuple)):
        return [str(x) for x in v if x]
    return [str(v)] if v else []


def _variants(s):
    s = s.lower()
    out = [s]
    if s.startswith("_") and len(s) > 1:
        out.append(s.lstrip("_"))
    return out


def _score(item, query, tokens, keys):
    """Return a sortable tuple, or None when the item does not match."""
    name_vals = []
    for i, k in enumerate(keys):
        raw = item.get(k)
        if i == 0 or isinstance(raw, (list, tuple)):
            for v in _vals(item, k):
                name_vals.extend(_variants(v))
    multi = len(tokens) > 1
    tier = None
    if query in name_vals:
        tier = 0
    elif not multi and any(v.startswith(query) for v in name_vals):
        tier = 1
    else:
        word_sets = [set(_WORD.findall(v)) for v in name_vals]
        if any(all(t in ws for t in tokens) for ws in word_sets):
            tier = 2
        elif any(all(t in v for t in tokens) for v in name_vals):
            tier = 3
    combined = " ".join(v.lower() for k in keys for v in _vals(item, k))
    if tier is None and all(t in combined for t in tokens):
        tier = 4
    ratio = 0.0
    if tier is None:
        for v in name_vals:
            ratio = max(ratio, difflib.SequenceMatcher(None, query, v).ratio())
        if ratio >= FUZZY_CUTOFF:
            tier = 5
        else:
            return None
    words = set(_WORD.findall(combined))
    hits = sum(1 for t in tokens if t in words)
    first = name_vals[0] if name_vals else ""
    return (tier, -hits, -ratio, len(first))


def find_scored(items, query, keys, limit=10):
    """Return [(tier, item)] best first. keys[0] is the name field; list-valued
    keys count as aliases."""
    query = " ".join(query.lower().split())
    tokens = query.split()
    if not tokens:
        return []
    scored = []
    for idx, item in enumerate(items):
        s = _score(item, query, tokens, keys)
        if s is not None:
            scored.append((s, idx, item))
    if not scored and len(tokens) > 1:
        # "toe kick" finds nothing as a phrase: fall back to items that match any one
        # word, those matching more words first
        for idx, item in enumerate(items):
            parts = [_score(item, t, [t], keys) for t in tokens if len(t) > 1]
            parts = [p for p in parts if p is not None and p[0] <= 4]
            if parts:
                best = min(parts)
                scored.append(((10 - len(parts),) + best, idx, item))
    scored.sort(key=lambda t: (t[0], t[1]))
    if limit and limit > 0:
        scored = scored[:limit]
    return [(s[0], item) for s, _i, item in scored]


def find(items, query, keys, limit=10):
    return [item for _t, item in find_scored(items, query, keys, limit)]


def nearest(name, pool, n=3):
    """Up to n pool names closest to name (substring/prefix first, then fuzzy)."""
    low = name.lower().strip()
    by_lower = {}
    for p in pool:
        by_lower.setdefault(str(p).lower(), str(p))
    out = []
    if low:
        for k, orig in by_lower.items():
            if k.startswith(low) or (len(low) >= 2 and low in k):
                out.append(orig)
                if len(out) >= n:
                    return out
    for m in difflib.get_close_matches(low, list(by_lower), n=n, cutoff=0.5):
        if by_lower[m] not in out:
            out.append(by_lower[m])
    return out[:n]
