# Can you trust what a medical chatbot tells you?

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/banner-dark.svg">
  <img alt="Tested on 33 questions. When the answer was not in the guidelines, it said so 9 times out of 9. When it was, it cited the right advice 24 times out of 24." src="figures/banner-light.svg" width="100%">
</picture>

**Only if you can check it. This one shows you the exact sentence every answer came from, in one click.**

A one-minute tour, with sound:

https://github.com/user-attachments/assets/da2ccb9b-1d6c-4a81-bddf-86c1a5007bec

*By Arjun Srikanth, GP registrar (family medicine trainee) and mathematician. Built with Claude Code.*

## Why I built it

Doctors already trust guidelines, but nobody has time to search 824 pages between patients. A chatbot is quick, but you can't rely on it if you can't see where the answer came from.

So this one can only answer from five US guidelines, and it has to prove it each time.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/answer-dark.svg">
  <img alt="A question and a short answer on the left. A yellow line joins a phrase in the answer to the highlighted sentence on page 62 of the kidney disease guideline on the right." src="figures/answer-light.svg" width="100%">
</picture>

## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/steps-dark.svg">
  <img alt="Four steps. 1: find the right pages. 2: write a short answer from only those pages. 3: check every quote in code. 4: show the source with one click." src="figures/steps-light.svg" width="100%">
</picture>

This is usually called RAG (retrieval-augmented generation): find the right pages first, then let the AI write from those pages only. If the guidelines don't cover the question, it says so in fixed words the AI can't change.

## What I found

### 1. Code can catch a made-up quote

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/check-dark.svg">
  <img alt="Every quote is checked in code. If a quote is not in the guideline, that statement is thrown away before you see it. If it is there, it is linked and highlighted." src="figures/check-light.svg" width="100%">
</picture>

A quote is either in the guideline or it isn't, so I check it with code, not with another AI.

### 2. Searching by words alone wasn't enough

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/search-dark.svg">
  <img alt="Out of 24 questions, searching by words found the right advice for 23. Searching by words and meaning found all 24. The one it missed asked about vaping, which the guideline calls electronic nicotine delivery systems." src="figures/search-light.svg" width="100%">
</picture>

I tested it on 33 questions: 24 the guidelines answer, and 9 they don't. Each question cost $0.0044 on average.

## If I were building a medical chatbot

> [!TIP]
> - **Keep old advice out.** These guidelines reprint their previous edition at the back, so I left that part out of the search.
> - **Keep the strength of the advice.** "We recommend" and "we suggest" mean different things to a doctor.
> - **Make "I don't know" a real answer.** Questions it doesn't cover, like type 1 diabetes or gout, should be refused, not guessed at.

## How far you can trust it

- A matching quote proves the words are in the guideline. It doesn't prove the summary read them correctly. That's why every quote is one click away.
- 33 questions is a small test, run once, and I wrote them alongside the app.
- It can't read flowcharts as pictures, only their text descriptions.
- It's a demonstration, not for use in patient care.

<details>
<summary><b>Try it yourself</b></summary>

You need Python 3.9 or later and an [OpenAI API key](https://platform.openai.com/api-keys). Without a key it still finds the right passages, but doesn't write summaries.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env              # then paste your key into .env
.venv/bin/python -m rag.build     # downloads the guidelines and builds the search
.venv/bin/python -m rag.app       # open http://localhost:8000
```

</details>

## Look closer

- [How it works in detail](docs/HOW-IT-WORKS.md), including the design choices and tests
- [A real screenshot](docs/screenshot.jpg)
- [The 33 test questions](eval/questions.json)
- [The code that checks each quote](rag/answer.py)

<sub>Guidelines: type 2 diabetes, chronic kidney disease, lipids, asthma and COPD, published by the US Department of Veterans Affairs and Department of Defense at [healthquality.va.gov](https://www.healthquality.va.gov). They're downloaded from there and not stored here. Search and answers use OpenAI models.</sub>
