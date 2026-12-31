"""Everything drawn from the PDFs themselves: page images and exact highlight positions."""
import io
import threading
from functools import lru_cache

import pypdfium2 as pdfium

from .config import GUIDELINES, PDF_DIR
from .parse import join_spans

_lock = threading.Lock()  # pdfium is not thread-safe
_open = {}


def _pdf(doc_id):
    if doc_id not in _open:
        _open[doc_id] = pdfium.PdfDocument(str(PDF_DIR / f"{doc_id}.pdf"))
    return _open[doc_id]


@lru_cache(maxsize=300)
def page_image(doc_id, page):
    with _lock:
        image = _pdf(doc_id)[page].render(scale=2).to_pil()
    out = io.BytesIO()
    image.convert("RGB").save(out, "JPEG", quality=82)
    return out.getvalue()


def highlight(index, passage, start, end):
    """Boxes covering passage text[start:end], as fractions of the page, one per line of print."""
    pages = index.docs[passage["doc"]]["pages"]
    _, origin = join_spans(pages, passage["spans"])
    ranges = {}
    for at in origin[start:end]:
        if at:
            lo, hi = ranges.get(at[0], (at[1], at[1]))
            ranges[at[0]] = (min(lo, at[1]), max(hi, at[1]))
    boxes = []
    with _lock:
        for page, (lo, hi) in sorted(ranges.items()):
            pg = _pdf(passage["doc"])[page]
            width, height = pg.get_size()
            tp = pg.get_textpage()
            rects = [tp.get_rect(i) for i in range(tp.count_rects(lo, hi - lo + 1))]
            for left, bottom, right, top in _merge_lines(rects):
                boxes.append({"page": page, "x": left / width, "y": 1 - top / height,
                              "w": (right - left) / width, "h": (top - bottom) / height})
    return boxes


def _merge_lines(rects):
    lines = []
    for left, bottom, right, top in rects:
        if right - left < 0.5 or top - bottom < 0.5:
            continue
        for ln in lines:
            overlap = min(top, ln[3]) - max(bottom, ln[1])
            if overlap > 0.5 * min(top - bottom, ln[3] - ln[1]):
                ln[0], ln[1] = min(ln[0], left), min(ln[1], bottom)
                ln[2], ln[3] = max(ln[2], right), max(ln[3], top)
                break
        else:
            lines.append([left, bottom, right, top])
    return lines


def known(doc_id):
    return doc_id in GUIDELINES
