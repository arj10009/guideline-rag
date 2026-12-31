# How the guideline chatbot works

Ask a clinical question on the left. Get a short answer drawn only from five published guidelines, and click any highlighted words to see the exact sentence they came from on the right.

The point of the project is trust: a summary of a guideline is only useful if you can check it in one click, and if it says nothing the guideline doesn't.

![A follow-up question on the left, answered from two guidelines. A yellow line joins a phrase in the answer to the highlighted sentence in the kidney disease guideline on the right.](screenshot.jpg)

**[Watch the one-minute tour](tour.mp4)** (no sound). The app plays the same tour when it opens, with a Skip button. It replays two real answers saved in [tour.json](../static/tour.json), so it costs nothing, and the waiting time is shortened.

> Demonstration only. Not for use in patient care.

## What it covers

Five US Department of Veterans Affairs and Department of Defense (VA/DoD) guidelines, 824 pages and 113 graded recommendations.

| Guideline | Edition | Recommendations |
|---|---|---|
| Type 2 diabetes | May 2023 | 26 |
| Chronic kidney disease | April 2025 | 23 |
| Lipid management | December 2025 | 24 |
| Asthma | March 2025 | 21 |
| COPD | September 2026 | 19 |

They overlap on purpose. Diabetes, kidney disease and lipids share drugs, and asthma and COPD share inhalers, so picking the right guideline is a real test of the search.

## Run it

Needs Python 3.9 or later and an [OpenAI API key](https://platform.openai.com/api-keys).

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env              # then paste your key into .env
.venv/bin/python -m rag.build     # downloads the guidelines and builds the search index
.venv/bin/python -m rag.app       # open http://localhost:8000
```

It also runs without a key. You get the closest guideline passages word for word, still linked to the page, but no summaries.

## How it works

1. **Read the PDFs by structure** ([parse.py](../rag/parse.py)). Text is split by recommendation and section, not by a fixed length. Every character keeps its position on the page.
2. **Search two ways** ([search.py](../rag/search.py)). Word search is good for drug names and numbers. Embedding search is good for everyday phrasing. Reciprocal rank fusion merges the two. If a discussion paragraph is found, the recommendation it explains comes with it.
3. **Write a cited answer** ([answer.py](../rag/answer.py)). The model sees only the passages found, has no web access or tools, and must give a word-for-word quote for each linked phrase.
4. **Check it in code.** Each quote is looked up in the guideline text. The match ignores only case, spacing, dash and quote-mark style, and reference numbers. If any quote in a statement can't be found, the whole statement is withheld. Numbers that don't appear in the quote are flagged.
5. **Show the source** ([pages.py](../rag/pages.py)). The quote's position becomes highlight boxes on the real page.

## Decisions worth knowing about

- **Old advice is kept out.** Each guideline has an appendix reprinting recommendations from its previous edition. Searching those could present outdated advice as current, so they are excluded, along with bibliographies and search strategies. They can still be read in the viewer.
- **Strength of advice is kept.** "We recommend" and "we suggest" mean different things, so the grade is shown with each source.
- **Refusals are fixed text.** When the guidelines don't answer a question, the app shows its own wording, never the model's.
- **Editions are pinned.** Each PDF is checked against a known fingerprint, so highlights can't drift if a guideline is updated.
- **No vector database.** There are about 1,150 passages. A NumPy array searches them instantly and is easier to run and review.

## How it is tested

```bash
.venv/bin/python -m pytest        # no key needed
.venv/bin/python -m eval.run      # search always; answers too if a key is set
```

- **Highlights:** for all 113 recommendations and a sample of discussion text, a test reads the words printed under each highlight box and compares them with the quote.
- **Completeness:** recommendations found are compared with each guideline's own summary table.
- **Made-up quotes:** a stand-in model returns quotes with one digit or one word changed. All must be withheld.
- **Questions:** [33 questions](../eval/questions.json), each with the recommendation it should cite. Nine should be refused, including near misses such as type 1 diabetes and gout.

**Results** (December 2026, `gpt-6.2-sol`, one run):

| Check | Result |
|---|---|
| Right recommendation reaches the model, word search only | 23 of 24 |
| Right recommendation reaches the model, word and meaning search | 24 of 24 |
| Answer cites the expected recommendation | 24 of 24 |
| Refuses when the guidelines don't cover it | 9 of 9 |
| Average cost per question | $0.0044 |

Word search missed "vaping", because the COPD guideline calls it "electronic nicotine delivery systems". Search by meaning finds it.

## Limits

- A matching quote proves the words are in the guideline. It doesn't prove the summary reads them correctly, which is why every quote is one click away.
- Algorithm flowcharts are searched through their text descriptions, not the images.
- The question set is small, and was written by the same process that built the app, so treat the scores as a sanity check.
- There is no login, so it only accepts connections from the computer it runs on.

The guidelines are published by VA/DoD at [healthquality.va.gov](https://www.healthquality.va.gov). They are downloaded from there and not stored in this repository.
