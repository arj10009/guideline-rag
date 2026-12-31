"""Measure the chatbot on eval/questions.json.   python -m eval.run

Search is always tested. With an OpenAI key, every question is also answered and checked,
which costs roughly the amount printed at the end.
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor

import openai

from rag.answer import answer
from rag.config import ANSWER_MODEL, ROOT, has_api_key
from rag.search import Index

index = Index()
questions = json.loads((ROOT / "eval" / "questions.json").read_text())
in_scope = [q for q in questions if q["doc"]]


def right_source(q, doc, recs):
    return doc == q["doc"] and bool(set(recs) & set(q["recs"]))


def test_search(client, name):
    def place(q):
        found = index.search(q["question"], client=client)
        return next((i for i, p in enumerate(found, 1) if right_source(q, p["doc"], p["recs"])), None)

    with ThreadPoolExecutor(6) as pool:
        places = list(pool.map(place, in_scope))
    print(f"\nSearch by {name}: right recommendation supplied for {sum(p is not None for p in places)}"
          f" of {len(places)} questions, ranked first for {places.count(1)}")
    for q, p in zip(in_scope, places):
        if p is None or p > 3:
            print(f"  {'missed' if p is None else f'place {p}'}: {q['question']}")


def test_answers(client):
    def one(q):
        try:
            return answer(index, q["question"], client)
        except Exception as e:  # keep going so one failure does not hide the rest
            return {"error": f"{type(e).__name__}: {e}"}

    with ThreadPoolExecutor(6) as pool:
        replies = list(pool.map(one, questions))
    good, cost, withheld, flagged = 0, 0, 0, 0
    print(f"\nAnswers from {ANSWER_MODEL}")
    for q, r in zip(questions, replies):
        if "error" in r:
            print(f"  ERROR    {q['question']}\n           {r['error']}")
            continue
        cost += (r["usage"] or {}).get("cost") or 0
        withheld += r["withheld"]
        flagged += sum(bool(p["unproven_figures"]) for p in r["points"])
        links = [s["link"] for p in r["points"] for s in p["segments"] if s["link"]]
        if q["doc"] is None:
            ok = r["status"] == "not_in_guidelines"
        else:
            wanted = {str(n) for n in q["recs"]}
            ok = r["status"] in ("answered", "partly_answered") and any(
                k["doc"] == q["doc"] and wanted & set(k["where"].replace("and", " ").split())
                for k in links if "ecommendation" in k["where"])
        good += ok
        if not ok:
            print(f"  WRONG    {q['question']}\n           {r['status']}: "
                  f"{sorted({k['doc'] + ' ' + k['where'] for k in links})}")
    (ROOT / "eval" / "results.json").write_text(json.dumps(
        [{"question": q["question"], **r} for q, r in zip(questions, replies)], indent=1, ensure_ascii=False))
    print(f"  {good} of {len(questions)} right: cited the expected recommendation, or refused when it should")
    print(f"  {withheld} statements withheld, {flagged} flagged for a number missing from the quote")
    print(f"  Cost ${cost:.3f}, about ${cost / len(questions):.4f} per question. Full answers: eval/results.json")
    return good == len(questions)


if __name__ == "__main__":
    test_search(None, "words only")
    if not has_api_key():
        print("\nNo OPENAI_API_KEY, so answers were not tested.")
        sys.exit()
    api = openai.OpenAI(timeout=90, max_retries=3)
    if index.semantic:
        test_search(api, "words and meaning")
    sys.exit(not test_answers(api))
