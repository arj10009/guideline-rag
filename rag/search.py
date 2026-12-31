"""Find the passages most likely to answer a question.

Two searches run side by side: BM25 (exact words, good for drug names and numbers) and
embeddings (meaning, good for everyday phrasing). Reciprocal rank fusion merges the two lists.
"""
import json
import math
import re
from collections import Counter, defaultdict

import numpy as np

from .build import fingerprint, searchable_text
from .config import EMBED_DIMS, EMBED_MODEL, INDEX_DIR, has_api_key

_STOP = set("a an and are as at be been but by can could did do does for from had has have how i if in "
            "into is it its me my of on or our should so that the their them there these they this to "
            "was we were what when which who why will with would you your about any".split())

# Short forms people type, mapped to the wording the guidelines use. Applied to questions only.
_EXPAND = {
    "t2dm": "type 2 diabetes mellitus", "a1c": "hba1c", "hba1c": "hba1c glycemic",
    "sglt2": "sodium-glucose cotransporter-2", "sglt2i": "sodium-glucose cotransporter-2 inhibitor",
    "glp1": "glucagon-like peptide-1", "cgm": "continuous glucose monitoring",
    "ckd": "chronic kidney disease", "egfr": "estimated glomerular filtration rate",
    "ascvd": "atherosclerotic cardiovascular disease", "ics": "inhaled corticosteroid",
    "laba": "long-acting beta agonist", "lama": "long-acting muscarinic antagonist",
    "saba": "short-acting beta agonist", "cac": "coronary artery calcium",
    "bp": "blood pressure", "feno": "fractional exhaled nitric oxide",
}


def tokenise(text):
    out = []
    for w in re.findall(r"[a-z0-9]+(?:[-/.][a-z0-9]+)*", text.lower()):
        parts = re.split(r"[-/.]", w)
        for t in (parts + ["".join(parts)] if len(parts) > 1 else parts):
            if t in _STOP or (len(t) < 2 and not t.isdigit()):
                continue
            if len(t) > 4 and t.endswith("ies"):
                t = t[:-3] + "y"
            elif len(t) > 3 and t.endswith("s") and not t.endswith(("ss", "us", "is")):
                t = t[:-1]
            out.append(t)
    return out


class BM25:
    def __init__(self, texts, k1=1.4, b=0.7):
        docs = [Counter(tokenise(t)) for t in texts]
        lengths = np.array([sum(d.values()) for d in docs], dtype=np.float32)
        self.n = len(docs)
        norm = k1 * (1 - b + b * lengths / lengths.mean())
        postings = defaultdict(list)
        for i, d in enumerate(docs):
            for term, tf in d.items():
                postings[term].append((i, tf))
        self.weights = {}
        for term, hits in postings.items():
            idf = math.log(1 + (self.n - len(hits) + 0.5) / (len(hits) + 0.5))
            ids = np.array([i for i, _ in hits])
            tf = np.array([t for _, t in hits], dtype=np.float32)
            self.weights[term] = (ids, idf * tf * (k1 + 1) / (tf + norm[ids]))

    def rank(self, query, top):
        words = tokenise(query)
        for w in list(words):
            words += tokenise(_EXPAND.get(w, ""))
        scores = np.zeros(self.n, dtype=np.float32)
        for term in set(words):
            if term in self.weights:
                ids, w = self.weights[term]
                scores[ids] += w
        best = np.argsort(-scores)[:top]
        return [int(i) for i in best if scores[i] > 0]


class Index:
    def __init__(self):
        path = INDEX_DIR / "index.json"
        if not path.exists():
            raise SystemExit("No search index yet. Run: python -m rag.build")
        data = json.loads(path.read_text())
        self.passages, self.docs = data["passages"], data["docs"]
        self.by_id = {p["id"]: p for p in self.passages}
        self.rec_passage = {(p["doc"], p["recs"][0]): p for p in self.passages
                            if p["kind"] == "recommendation"}
        self.bm25 = BM25([searchable_text(p) for p in self.passages])
        self.vectors = None
        vec = INDEX_DIR / "vectors.npz"
        if vec.exists():
            saved = np.load(vec)
            if str(saved["fingerprint"]) == fingerprint(self.passages):
                self.vectors = saved["vectors"]

    @property
    def semantic(self):
        return self.vectors is not None and has_api_key()

    def _rank_by_meaning(self, client, queries, top):
        r = client.embeddings.create(model=EMBED_MODEL, input=queries, dimensions=EMBED_DIMS)
        return [[int(i) for i in np.argsort(-(self.vectors @ np.array(d.embedding, dtype=np.float32)))[:top]]
                for d in r.data]

    def search(self, question, previous=None, client=None, k=8):
        """Best passages for a question. `previous` lets a follow-up lean on the last question."""
        queries = [question] + ([f"{previous} {question}"] if previous else [])
        rankings = [self.bm25.rank(q, 40) for q in queries]
        if client is not None and self.vectors is not None:
            rankings += self._rank_by_meaning(client, queries, 40)
        fused = defaultdict(float)
        for ranking in rankings:
            for place, i in enumerate(ranking):
                fused[i] += 1 / (30 + place)
        best = [self.passages[i] for i in sorted(fused, key=fused.get, reverse=True)[:k]]

        # A discussion paragraph rarely restates the advice it explains, so bring that along too.
        found = {p["id"] for p in best}
        for p in list(best):
            for n in p["recs"]:
                rec = self.rec_passage.get((p["doc"], n))
                if rec and rec["id"] not in found and len(best) < k + 6:
                    found.add(rec["id"])
                    best.append(rec)
        return best
