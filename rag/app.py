"""The web server.   python -m rag.app   then open http://localhost:8000"""
import json
import logging
import os
from typing import Optional

import openai
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .answer import AnswerError, answer_steps
from .config import ANSWER_MODEL, GUIDELINES, PDF_DIR, ROOT, has_api_key
from .pages import known, page_image
from .search import Index

log = logging.getLogger("rag")
app = FastAPI(title="Guideline chatbot", docs_url=None, redoc_url=None)
index = Index()
client = openai.OpenAI(timeout=60, max_retries=2) if has_api_key() else None
showcase = json.loads((ROOT / "eval" / "questions.json").read_text())


class Ask(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    previous: Optional[str] = Field(default=None, max_length=500)


@app.get("/api/setup")
def setup():
    return {
        "mode": "answers" if client else "passages_only",
        "search": "words and meaning" if index.semantic else "words",
        "model": ANSWER_MODEL,
        "guidelines": [
            {"id": d, "short": g["short"], "title": g["title"], "date": g["date"], "url": g["url"],
             "sizes": index.docs[d]["sizes"],
             "left_out": index.docs[d]["left_out"]}
            for d, g in GUIDELINES.items()
        ],
        "questions": [{"question": q["question"], "group": q["group"], "doc": q["doc"]} for q in showcase if q.get("show")],
    }


@app.post("/api/ask")
def ask(body: Ask):
    """One JSON object per line, so the page can show what was found while the answer is written."""
    def lines():
        try:
            for step in answer_steps(index, body.question.strip(), client, body.previous):
                yield json.dumps(step) + "\n"
        except Exception as e:
            yield json.dumps({"error": explain(e)}) + "\n"
    return StreamingResponse(lines(), media_type="application/x-ndjson")


def explain(e):
    """What went wrong and what to do about it, in words for the person using the app."""
    if isinstance(e, AnswerError):
        return str(e)
    if isinstance(e, openai.AuthenticationError):
        return "OpenAI rejected the API key. Check OPENAI_API_KEY in the .env file, then restart."
    if isinstance(e, openai.RateLimitError):
        return ("OpenAI refused the request because of a rate limit or no remaining credit. "
                "Check billing on your OpenAI account, then ask again.")
    if isinstance(e, openai.APITimeoutError):
        return "OpenAI took too long to reply. Ask again."
    if isinstance(e, openai.APIConnectionError):
        return "Could not reach OpenAI. Check the internet connection, then ask again."
    log.error("Could not answer", exc_info=e)
    return "Something went wrong while answering. The terminal has the details."


@app.get("/page/{doc}/{page}.jpg")
def page(doc: str, page: int):
    if not known(doc) or not 0 <= page < len(index.docs[doc]["sizes"]):
        raise HTTPException(404)
    return Response(page_image(doc, page), media_type="image/jpeg",
                    headers={"Cache-Control": "public, max-age=86400"})


@app.get("/pdf/{doc}.pdf")
def pdf(doc: str):
    if not known(doc):
        raise HTTPException(404)
    return FileResponse(PDF_DIR / f"{doc}.pdf", media_type="application/pdf")


app.mount("/", StaticFiles(directory=ROOT / "static", html=True), name="static")

if __name__ == "__main__":
    # Local only: this app has no login, and every question spends the owner's OpenAI credit.
    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("PORT", "8000")), log_level="warning")
