"""Checks on the real guidelines. Run `python -m rag.build` first."""
import re
from collections import Counter

import pypdfium2 as pdfium
import pytest

from rag.config import GUIDELINES, PDF_DIR
from rag.pages import highlight
from rag.search import Index
from rag.text import canonical, normalise


@pytest.fixture(scope="session")
def index():
    return Index()


def words(text):
    return Counter(re.findall(r"[a-z0-9]+", canonical(normalise(text)[0])))


@pytest.mark.parametrize("doc", GUIDELINES)
def test_highlight_covers_the_quoted_words_and_little_else(index, doc):
    """Read the text printed under each highlight box and compare it with the quote."""
    pdf = pdfium.PdfDocument(str(PDF_DIR / f"{doc}.pdf"))
    recs = [p for p in index.passages if p["doc"] == doc and p["kind"] == "recommendation"]
    body = [p for p in index.passages if p["doc"] == doc and p["kind"] == "text" and p["recs"]][::4]
    for p in recs + body:
        spaces = [m.start() for m in re.finditer(" ", p["text"])]
        start = spaces[len(spaces) // 4] + 1
        end = next((s for s in spaces if s > start + 150), len(p["text"]))
        printed = ""
        for b in highlight(index, p, start, end):
            page = pdf[b["page"]]
            w, h = page.get_size()
            printed += page.get_textpage().get_text_bounded(
                b["x"] * w - 0.5, (1 - b["y"] - b["h"]) * h - 0.5, (b["x"] + b["w"]) * w + 0.5, (1 - b["y"]) * h + 0.5) + " "
        quoted, covered = words(p["text"][start:end]), words(printed)
        where = f"{p['id']} on page {p['page'] + 1}"
        assert not quoted - covered, f"{where}: not highlighted: {quoted - covered}"
        assert sum((covered - quoted).values()) <= 3, f"{where}: also highlighted: {covered - quoted}"


@pytest.mark.parametrize("doc", GUIDELINES)
def test_every_recommendation_in_the_summary_table_was_found(index, doc):
    """The guideline's own summary table is an independent list of what should be there."""
    pages = index.docs[doc]["pages"]
    start = next(i for i, t in enumerate(pages) if i > 5 and "Evidence-Based Clinical Practice Recommendations" in t)
    found = {p["recs"][0]: p for p in index.passages if p["doc"] == doc and p["kind"] == "recommendation"}
    first_body = min(p["page"] for p in found.values())
    table = "\n".join(pages[start:first_body + 1])
    numbers = {int(n) for n in re.findall(r"^\s*(\d{1,2})\.(?:\s|$)", table, re.M)}
    assert numbers and numbers <= set(found), sorted(numbers - set(found))
    assert max(numbers) == max(found)


@pytest.mark.parametrize("doc", GUIDELINES)
def test_previous_edition_is_not_searchable(index, doc):
    old = [x for x in index.docs[doc]["left_out"] if "previous edition" in x["why"]]
    assert old, "expected an appendix listing the previous edition's recommendations"
    after = [x["page"] for x in index.docs[doc]["left_out"] if x["page"] > old[0]["page"]]
    old_pages = set(range(old[0]["page"], min(after)))
    used = {span[0] for p in index.passages if p["doc"] == doc for span in p["spans"]}
    assert not used & old_pages
