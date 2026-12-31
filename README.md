# Can you trust what a medical chatbot tells you?

**Only if you can check it. This one shows you the exact sentence every answer came from, in one click.**

A one-minute tour, with sound:





https://github.com/user-attachments/assets/da2ccb9b-1d6c-4a81-bddf-86c1a5007bec





Ask a clinical question on the left. You get a short answer drawn only from five US clinical guidelines (824 pages). Click any yellow words, and the page they came from opens on the right with the sentence highlighted.

![A question and answer on the left. A yellow line joins a phrase in the answer to the highlighted sentence in the guideline on the right.](docs/screenshot.jpg)

*By Arjun Srikanth, GP registrar (family medicine trainee) and mathematician. Built with Claude Code.*

## Why I did this

Doctors can't rely on a chatbot if they can't see where its answers come from. Guidelines are the source they already trust, but nobody has time to search 824 pages between patients.

So I built a chatbot that can only answer from the guidelines, and has to prove it each time. This is usually called RAG (retrieval-augmented generation): find the right pages first, then let the AI write from those pages only.

## How it works

1. **Find the right passages.** It searches by exact words, which is good for drug names, and by meaning, which is good for everyday phrasing. Then it merges the two.
2. **Write a short answer.** The AI sees only the passages it found. It has to give a word-for-word quote for everything it links.
3. **Check every quote in code.** If a quote isn't really in the guideline, that statement is thrown away before you see it.
4. **Show the source.** The quote is highlighted on the real page, with how strong the recommendation is.

If the guidelines don't cover the question, it says so in fixed words that the AI can't change.

## What I found

I tested it on 33 questions. 24 had an answer in the guidelines and 9 didn't.

| | Result |
|---|---|
| Cited the right recommendation | 24 of 24 |
| Refused when the guidelines didn't cover it | 9 of 9 |
| Average cost per question | $0.0044 |

**Searching by words alone wasn't enough.** It found the right recommendation for 23 of the 24 questions. The one it missed asked about "vaping", which the lung disease guideline calls "electronic nicotine delivery systems". Searching by meaning found it.

## What I'd take from this if I were building a medical chatbot

- **Check quotes with code, not with another AI.** A quote is either in the document or it isn't.
- **Keep old advice out.** These guidelines reprint their previous edition at the back. Searching that could serve up outdated advice as current, so I left it out.
- **Keep the strength of the advice.** "We recommend" and "we suggest" mean different things to a doctor.
- **Make "I don't know" a real answer.** Trick questions like type 1 diabetes or gout should be refused, not guessed at.

## How far you can trust it

- A matching quote proves the words are in the guideline. It doesn't prove the summary read them correctly. That's why every quote is one click away.
- 33 questions is a small test, run once, and the questions were written alongside the app. Treat the scores as a sanity check.
- It can't read flowcharts as pictures, only their text descriptions.
- It's a demonstration, not for use in patient care.

## Try it

You need Python 3.9 or later and an [OpenAI API key](https://platform.openai.com/api-keys). Without a key it still finds the right passages, but doesn't write summaries.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env              # then paste your key into .env
.venv/bin/python -m rag.build     # downloads the guidelines and builds the search
.venv/bin/python -m rag.app       # open http://localhost:8000
```

## Look closer

- [How it works in detail](docs/HOW-IT-WORKS.md), including the design choices and tests
- [The 33 test questions](eval/questions.json)
- [The code that checks each quote](rag/answer.py)

<sub>Guidelines: type 2 diabetes, chronic kidney disease, lipids, asthma and COPD, published by the US Department of Veterans Affairs and Department of Defense at [healthquality.va.gov](https://www.healthquality.va.gov). They're downloaded from there and not stored here. Search and answers use OpenAI models.</sub>
