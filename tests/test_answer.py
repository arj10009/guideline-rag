"""The checks that stand between the model and the reader, using a stand-in for OpenAI."""
import json
from types import SimpleNamespace as NS

import pytest

from rag.answer import Draft, answer, figures, link
from rag.config import ROOT
from rag.search import Index
from rag.text import find_quote, normalise

TARGET = "We suggest an HbA1c range of 7.0–8.5% for most patients, if it can be safely achieved."


@pytest.fixture(scope="session")
def index():
    return Index()


class FakeOpenAI:
    """Returns a prepared draft, and records what it was sent."""

    def __init__(self, status="answered", points=(), not_covered=None):
        self.draft = Draft(status=status, not_covered=not_covered, points=[
            {"segments": [{"text": t, "source": s, "quote": q} for t, s, q in p]} for p in points])
        self.responses = self

    def parse(self, **request):
        self.request = request
        usage = NS(input_tokens=1000, output_tokens=100, input_tokens_details=NS(cached_tokens=0))
        return NS(status="completed", output_parsed=self.draft, usage=usage)


def run(index, **draft):
    client = FakeOpenAI(**draft)
    index.vectors = None
    return answer(index, "What HbA1c range is suggested for most patients?", client), client


def test_true_quote_becomes_a_link_to_the_right_page(index):
    r, _ = run(index, points=[[("Aim for ", None, None), ("7.0–8.5%", "S1", TARGET)]])
    link = r["points"][0]["segments"][1]["link"]
    assert (link["doc"], link["page"] + 1, link["where"], link["grade"]) == \
        ("diabetes", 42, "Recommendation 10", "Weak for")
    assert link["boxes"] and r["withheld"] == 0


@pytest.mark.parametrize("quote", [
    TARGET.replace("8.5", "8.0"),                     # one digit changed
    TARGET.replace("suggest", "recommend"),           # advice made firmer
    "Metformin is the first choice for all adults with diabetes.",
    "", None,
])
def test_statement_with_an_invented_quote_is_withheld(index, quote):
    r, _ = run(index, points=[[("Aim for 7.0–8.5%", "S1", TARGET)], [("Another claim", "S1", quote)]])
    assert len(r["points"]) == 1 and r["withheld"] == 1


def test_statement_with_no_quote_at_all_is_withheld(index):
    r, _ = run(index, points=[[("Everyone should take metformin.", None, None)]])
    assert r["status"] == "could_not_verify" and r["withheld"] == 1


def test_number_missing_from_the_quote_is_flagged(index):
    r, _ = run(index, points=[[("Aim for 6.5% in type 2 diabetes", "S1", TARGET)]])
    assert r["points"][0]["unproven_figures"] == ["6.5"]


def test_edition_year_is_not_flagged(index):
    r, _ = run(index, points=[[("The 2023 guideline suggests ", None, None), ("7.0–8.5%", "S1", TARGET)]])
    assert r["points"][0]["unproven_figures"] == []


def test_refusal_shows_nothing_the_model_wrote(index):
    r, _ = run(index, status="not_in_guidelines", points=[[("From memory, ", None, None)]])
    assert r["status"] == "not_in_guidelines" and r["points"] == []


def test_model_gets_no_tools_and_nothing_is_stored(index):
    _, client = run(index, points=[])
    assert "tools" not in client.request and client.request["store"] is False


def test_figures_ignores_names():
    assert figures("Type 2 diabetes, SGLT-2, Recommendation 10: aim for 7.0–8.5%") == {"7.0", "8.5"}


def test_positions_survive_cleaning():
    raw = "low\ufffequality\r\nevidence.(84–86) In\u00a0adults (40-75)"
    text, pos = normalise(raw)
    assert text == "low-quality evidence. In adults (40-75)"
    assert all(raw[p] == c or raw[p] in "\ufffe\r\n\u00a0" for c, p in zip(text, pos))


def test_find_quote_is_exact():
    assert find_quote("aim for a range of 7 to 8", "They Aim for a range of 7 to 8 percent") == (5, 30)
    assert find_quote("aim for a range of 7 to 9", "They Aim for a range of 7 to 8 percent") is None


def test_saved_tour_answers_still_match_the_guidelines(index):
    saved = json.loads((ROOT / "static" / "tour.json").read_text())
    links = [s["link"] for turn in saved for p in turn["steps"][-1]["result"]["points"] for s in p["segments"] if s["link"]]
    assert {l["doc"] for l in links} == {"diabetes", "ckd"}
    for l in links:
        fresh = [link(index, p, *at) for p in index.passages if p["doc"] == l["doc"]
                 for at in [find_quote(l["quote"], p["text"])] if at]
        assert l in fresh
