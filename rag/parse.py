"""Turn a guideline PDF into passages that follow its own structure.

Each passage keeps the page and character ranges it came from. Sections that would make
answers wrong or noisy are left out of search, but stay visible in the document viewer.
"""
import ctypes
import re

import pypdfium2 as pdfium
import pypdfium2.raw as raw

from .text import normalise

TARGET, LIMIT = 900, 1500  # characters per passage

# Section titles that are not searchable. The recommendation categorisation appendix matters
# most: it reprints the PREVIOUS edition's recommendations, which must never be quoted as current.
EXCLUDED = [
    ("Recommendation Categorization", "recommendations from the previous edition"),
    ("Evidence Table", "duplicates the recommendations"),
    ("Guideline Development", "how the guideline was written"),
    ("Participant List", "contributors"),
    ("Patient Focus Group", "how the guideline was written"),
    ("Literature Review", "database search strings"),
    ("Abbreviation", "abbreviation list"),
    ("References", "bibliography"),
]

_H1 = re.compile(r"^([IVX]+\.|Appendix [A-Z]\b|References$)")
_H1_SMALL = re.compile(r"^[IVX]{2,}\.\s")  # one guideline sets a chapter title in body size
_H2 = re.compile(r"^[A-Z]\.\s?\S")
_REC = re.compile(r"^(\d{1,2})\.\s*(.*)")
# "not against" and a missing closing bracket are typos in the published documents.
_GRADE = re.compile(r"\((Strong for|Weak for|Neither for no[rt] against|Strong against|Weak against)\s*\|[^)]*(\)?)")


class Line:
    __slots__ = ("page", "start", "end", "text", "size", "bold", "coloured", "white")

    def __init__(self, page, start, end, text, size, bold, rgb):
        self.page, self.start, self.end, self.text = page, start, end, text
        self.size, self.bold = size, bold
        self.white = rgb == (255, 255, 255)
        self.coloured = rgb[2] > 60 and rgb[2] > rgb[0] + 40 and not self.white


def read_lines(pdf):
    """Yield every line below the running header, plus each page's raw text and size."""
    lines, pages, sizes = [], [], []
    for n in range(len(pdf)):
        page = pdf[n]
        sizes.append(page.get_size())
        tp = page.get_textpage()
        text = tp.get_text_range()
        if len(text) != tp.count_chars():
            raise ValueError(f"page {n + 1}: text and character positions do not line up")
        pages.append(text)
        at = 0
        for i, piece in enumerate(text.split("\r\n")):
            stripped = piece.strip()
            if stripped and not (i < 4 and _is_header(stripped)):
                first = at + len(piece) - len(piece.lstrip())
                rgba = [ctypes.c_uint() for _ in range(4)]
                raw.FPDFText_GetFillColor(tp, first, *rgba)
                lines.append(Line(n, first, at + len(piece.rstrip()), stripped,
                                  raw.FPDFText_GetFontSize(tp, first),
                                  raw.FPDFText_GetFontWeight(tp, first) >= 600,
                                  tuple(c.value for c in rgba[:3])))
            at += len(piece) + 2
    return lines, pages, sizes


def _is_header(s):
    return bool(re.search(r"^VA/DoD Clinical Practice Guideline", s, re.I)
                or re.search(r"Page \d+ of \d+$", s)
                or re.fullmatch(r"[A-Z][a-z]+ 20\d\d", s))


def _excluded(title):
    return next((why for key, why in EXCLUDED if key.lower() in title.lower()), None)


def parse(doc_id, path):
    pdf = pdfium.PdfDocument(str(path))
    lines, pages, sizes = read_lines(pdf)
    passages, left_out = [], []
    h1 = h2 = ""
    started = False          # true once the table of contents is behind us
    recs, in_recs_section, past_table, mode = [], False, False, "body"
    buf = []

    def flush(kind="text", rec=None, grade=None):
        nonlocal buf
        if not buf:
            return
        spans = []
        for ln in buf:
            if spans and spans[-1][0] == ln.page:
                spans[-1][2] = ln.end
            else:
                spans.append([ln.page, ln.start, ln.end])
        buf = []
        text, _ = join_spans(pages, spans)
        if len(text) < 40:
            return
        passages.append({
            "id": f"{doc_id}-{len(passages):04d}", "doc": doc_id, "kind": kind,
            "section": " › ".join(x for x in (h1, h2) if x),
            "recs": [rec] if rec else list(recs), "grade": grade,
            "page": spans[0][0], "spans": spans, "text": text,
        })

    i = 0
    while i < len(lines):
        ln = lines[i]
        s = ln.text
        if ln.coloured and ((ln.size >= 13.8 and _H1.match(s)) or (ln.bold and _H1_SMALL.match(s))):
            flush()
            started = True
            # Long titles wrap onto a second line in the same style.
            while i + 1 < len(lines) and lines[i + 1].size >= 13.8 and lines[i + 1].coloured \
                    and not _H1.match(lines[i + 1].text):
                i += 1
                s += " " + lines[i].text
            h1, h2, recs, mode, past_table = s, "", [], "body", False
            in_recs_section = bool(re.match(r"^IX\.\s*Recommendations", s))
            why = _excluded(h1)
            if why:
                left_out.append({"section": h1, "page": ln.page, "why": why})
            i += 1
            continue
        if not started or _excluded(h1):
            i += 1
            continue
        if ln.coloured and _H2.match(s) and (ln.size >= 12.5 or ln.bold) and len(s) < 120:
            flush()
            h2, recs, mode, past_table = s, [], "body", True
            i += 1
            continue
        if in_recs_section and ln.coloured and re.fullmatch(r"Recommendations?", s):
            flush()
            recs, mode, past_table = [], "rec", True
            i += 1
            continue
        # The summary table that opens this section repeats every recommendation word for word.
        if in_recs_section and not past_table:
            i += 1
            continue
        if in_recs_section and ln.coloured and s == "Discussion":
            flush()
            mode = "body"
            i += 1
            continue
        if mode == "rec":
            m = _REC.match(s)
            if m and buf:
                flush()
            buf.append(ln)
            joined, _ = join_spans(pages, [[b.page, b.start, b.end] for b in buf])
            grade = _GRADE.search(joined)
            following = lines[i + 1].text if i + 1 < len(lines) else ""
            if grade and (grade.group(2) or following == "Discussion" or _REC.match(following)):
                num = _REC.match(joined)
                n = int(num.group(1)) if num else None
                flush("recommendation", n, grade.group(1).replace("not against", "nor against"))
                if n:
                    recs.append(n)
            i += 1
            continue
        if ln.white or (ln.bold and ln.coloured):  # sidebar and table titles start a new passage
            flush()
        buf.append(ln)
        size = sum(len(b.text) + 1 for b in buf)
        if (size >= TARGET and re.search(r"[.:;)]$", s)) or size >= LIMIT:
            flush()
        i += 1
    flush()
    numbers = [p["recs"][0] if p["recs"] else 0 for p in passages if p["kind"] == "recommendation"]
    if numbers != list(range(1, len(numbers) + 1)) or not numbers:
        raise ValueError(f"{doc_id}: recommendations are not numbered 1 to N: {numbers}")
    return {"passages": passages, "pages": pages, "sizes": sizes, "left_out": left_out}


def join_spans(pages, spans):
    """Clean text for a list of [page, start, end], with each character's (page, index)."""
    raw_text, origin = [], []
    for page, start, end in spans:
        if raw_text:
            raw_text.append(" ")
            origin.append(None)
        raw_text.append(pages[page][start:end])
        origin.extend((page, k) for k in range(start, end))
    text, pos = normalise("".join(raw_text))
    return text, [origin[p] for p in pos]
