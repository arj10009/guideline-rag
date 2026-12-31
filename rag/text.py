"""Text normalisation that never loses track of where each character sits on the page.

`normalise` turns raw PDF text into clean prose and returns, for every output character, the
index of the raw character it came from. That map is what lets a quoted sentence be traced
back to exact coordinates on the page.
"""
import re

# Reference markers such as ".(84)" or "trials(84-86)": printed directly after a word or
# punctuation with no space, so ordinary brackets like "aged (40-75)" are left alone.
_REF = re.compile(r"(?<=[\w.,;:%)\]’”])\(\d{1,3}(?:\s?[,–-]\s?\d{1,3})*\)")
_BULLETS = "\uf0a1\uf0ae\uf0b7\uf0a7·▪■●"

# One-to-one replacements, applied only when comparing, so positions are unaffected.
_CANON = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "‑": "-",
                        "−": "-", "\u00a0": " ", "\u202f": " ", "\u2009": " "})


def normalise(raw: str):
    """Return (clean_text, positions) where positions[i] is the raw index of clean_text[i]."""
    skip = set()
    for m in _REF.finditer(raw):
        skip.update(range(m.start(), m.end()))
    out, pos = [], []
    for i, ch in enumerate(raw):
        if i in skip:
            continue
        if ch == "\ufffe":  # pdfium's marker for a hyphen at a line end
            ch = "-"
        elif ch in _BULLETS:
            ch = "•"
        elif "\ue000" <= ch <= "\uf8ff" or ch in "\u200b\ufeff\u00ad":
            continue
        if ch.isspace():
            if not out or out[-1] == " ":
                continue
            ch = " "
        out.append(ch)
        pos.append(i)
    while out and out[-1] == " ":
        out.pop()
        pos.pop()
    return "".join(out), pos


def canonical(s: str) -> str:
    """Same-length form for comparison: case, dash and quote style ignored."""
    s = s.translate(_CANON)
    return "".join(c.lower() if len(c.lower()) == 1 else c for c in s)


def find_quote(quote: str, text: str):
    """Locate a verbatim quote in clean text. Returns (start, end) or None. Never fuzzy."""
    q, _ = normalise(quote)
    q = canonical(q).strip(" \"'")
    q = re.sub(r"^(\.\.\.|…)\s*|\s*(\.\.\.|…)$", "", q)
    if len(q) < 12:
        return None
    hay = canonical(text)
    at = hay.find(q)
    if at < 0 and q[-1] in ".,;:":
        q = q[:-1]
        at = hay.find(q)
    return None if at < 0 else (at, at + len(q))
