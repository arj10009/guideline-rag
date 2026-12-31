"""Download the guidelines, split them into passages and build the search index.

    python -m rag.build

Run it again after adding an OpenAI key to add meaning-based search (costs about a cent).
"""
import hashlib
import json
import urllib.request
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

import numpy as np

from .config import EMBED_DIMS, EMBED_MODEL, GUIDELINES, INDEX_DIR, PDF_DIR, has_api_key
from .parse import parse


def fetch(doc_id):
    """Download one guideline if needed and confirm it is the exact edition we expect."""
    g, path = GUIDELINES[doc_id], PDF_DIR / f"{doc_id}.pdf"
    if not path.exists():
        req = urllib.request.Request(g["url"], headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=120) as r:
            data = r.read()
        if hashlib.sha256(data).hexdigest() == g["sha256"]:
            path.write_bytes(data)
        else:
            raise SystemExit(f"{doc_id}: the file at {g['url']} is not the edition this project "
                             "was built for. Check the new edition before updating its sha256.")
    if hashlib.sha256(path.read_bytes()).hexdigest() != g["sha256"]:
        raise SystemExit(f"{doc_id}: {path} does not match the expected edition. Delete it and rebuild.")
    return path


def _parse(doc_id):
    return doc_id, parse(doc_id, PDF_DIR / f"{doc_id}.pdf")


def searchable_text(p):
    """What gets indexed: the passage plus where it sits, so 'COPD' finds the COPD guideline."""
    return f"{GUIDELINES[p['doc']]['title']}. {p['section']}. {p['text']}"


def fingerprint(passages):
    joined = "\n".join(searchable_text(p) for p in passages)
    return hashlib.sha256(f"{EMBED_MODEL}:{EMBED_DIMS}:{joined}".encode()).hexdigest()


def embed_all(passages):
    from openai import OpenAI
    client = OpenAI()
    texts = [searchable_text(p) for p in passages]
    batches = [texts[i:i + 100] for i in range(0, len(texts), 100)]

    def one(batch):
        r = client.embeddings.create(model=EMBED_MODEL, input=batch, dimensions=EMBED_DIMS)
        return [d.embedding for d in r.data], r.usage.total_tokens

    with ThreadPoolExecutor(4) as pool:
        done = list(pool.map(one, batches))
    vectors = np.array([v for vs, _ in done for v in vs], dtype=np.float32)
    return vectors, sum(t for _, t in done)


def main():
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(fetch, GUIDELINES))
    with ProcessPoolExecutor(min(5, len(GUIDELINES))) as pool:
        parsed = dict(pool.map(_parse, GUIDELINES))

    passages = [p for doc in GUIDELINES for p in parsed[doc]["passages"]]
    index = {
        "passages": passages,
        "docs": {d: {k: parsed[d][k] for k in ("pages", "sizes", "left_out")} for d in GUIDELINES},
    }
    (INDEX_DIR / "index.json").write_text(json.dumps(index, ensure_ascii=False))
    for d in GUIDELINES:
        recs = sum(p["kind"] == "recommendation" for p in parsed[d]["passages"])
        print(f"{d:9} {len(parsed[d]['pages']):4} pages  {len(parsed[d]['passages']):4} passages  "
              f"{recs:3} recommendations")

    vectors_file, print_id = INDEX_DIR / "vectors.npz", fingerprint(passages)
    if vectors_file.exists() and str(np.load(vectors_file)["fingerprint"]) == print_id:
        print("Meaning-based search is already up to date.")
    elif has_api_key():
        vectors, tokens = embed_all(passages)
        np.savez(vectors_file, vectors=vectors, fingerprint=print_id)
        print(f"Added meaning-based search: {tokens:,} tokens, about ${tokens * 0.02 / 1e6:.3f}.")
    else:
        print("No OPENAI_API_KEY, so only keyword search is available. Add a key and run this again.")


if __name__ == "__main__":
    main()
