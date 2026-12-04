"""Shared pieces of the UCS linters: the Finding record, script reading, language detection."""
from __future__ import annotations

import codecs
import re
from dataclasses import dataclass, field
from typing import List

SEVERITIES = ("error", "warning", "hint")


@dataclass
class Finding:
    severity: str            # "error" | "warning" | "hint"
    rule: str                # short kebab-case rule id, e.g. "m-endif"
    line: int                # 1-based
    col: int                 # 1-based
    message: str
    suggestions: List[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "severity": self.severity, "rule": self.rule, "line": self.line,
            "col": self.col, "message": self.message, "suggestions": list(self.suggestions),
        }


def decode_script(raw: bytes) -> str:
    """Decode script bytes without ever raising: BOMs first, then UTF-8, then cp1255, then latin-1."""
    if raw.startswith(codecs.BOM_UTF8):
        return raw[3:].decode("utf-8", errors="replace")
    if raw.startswith(codecs.BOM_UTF16_LE) or raw.startswith(codecs.BOM_UTF16_BE):
        return raw.decode("utf-16", errors="replace")
    # UTF-16 without a BOM: every other byte is NUL for mostly-ASCII text.
    if len(raw) >= 4 and raw[1::2].count(0) > len(raw) // 4:
        return raw.decode("utf-16-le", errors="replace")
    for enc in ("utf-8", "cp1255"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def read_script(path) -> str:
    """Read a script file in whatever encoding it was saved; newlines normalised to \\n."""
    with open(path, "rb") as fh:
        text = decode_script(fh.read())
    return text.replace("\r\n", "\n").replace("\r", "\n")


_JS_SIGNS = (
    re.compile(r"\b_this\s*\."), re.compile(r"\b_cab\s*\."), re.compile(r"\b_cvSystem\b"),
    re.compile(r"\b_cvMath\b"), re.compile(r"\b_cvString\b"),
    re.compile(r"^\s*//", re.M), re.compile(r"/\*"),
    re.compile(r"^\s*(var|let|const)\s+[A-Za-z_$]", re.M),
    re.compile(r"\bfunction\s*[A-Za-z_$]*\s*\("), re.compile(r"=>"),
    re.compile(r"\)\s*\{\s*$", re.M), re.compile(r"^\s*\}\s*(else\b.*)?$", re.M),
)
_M_SIGNS = (
    re.compile(r"^\s*for\s+each\s+.+\s+\w+\s*(;.*)?$", re.I | re.M),
    re.compile(r"\bend\s+if\b", re.I), re.compile(r"\bthen\s*(;.*)?$", re.I | re.M),
    re.compile(r"^\s*;", re.M), re.compile(r"<(meas|int|bool|text|deg|dec|style|desc|val|crncy)>", re.I),
    re.compile(r"\bdim\s+\w+\s+as\s+new\b", re.I), re.compile(r"\bend\s+while\b", re.I),
)


def detect_language(text: str) -> str:
    """Return "js" for a JavaScript UCS, "m" for the classic macro language.

    Scores the signs of each language; a tie (including an empty script) is "m",
    the far more common kind.
    """
    js = sum(len(p.findall(text)) for p in _JS_SIGNS)
    m = sum(len(p.findall(text)) for p in _M_SIGNS)
    return "js" if js > m else "m"
