"""
ExamMate AI — AI Study Buddy Service

Provides RAG-style (Retrieval Augmented Generation) Q&A over
the user's uploaded notes.

Pipeline:
  1. User uploads notes → text is chunked into segments
  2. User asks a question → relevant chunks are retrieved via keyword overlap scoring
  3. Top chunks + question → Groq API call with "answer only from context" constraint
  4. Response returned to chat UI

Reuses:
  - utils.text_preprocessing.chunk_tokens() for chunking
  - utils.gemini_ai._call_groq() for the API call
"""

import json
import re
from collections import Counter
from typing import Optional

from utils.gemini_ai import AIAPIError, _call_ai
from utils.text_preprocessing import chunk_tokens, tokenize_text


# -------------------------------------------------------------------
# Chunking
# -------------------------------------------------------------------

def chunk_text(text: str, chunk_size: int = 300, overlap: int = 30) -> list[str]:
    """
    Split *text* into overlapping chunks for retrieval.

    Parameters
    ----------
    text : str
        The cleaned or raw text to split.
    chunk_size : int
        Number of tokens per chunk.
    overlap : int
        Number of overlapping tokens between consecutive chunks.

    Returns
    -------
    list[str]
        List of text chunks.
    """
    tokens = tokenize_text(text)
    if not tokens:
        return []
    return chunk_tokens(tokens, chunk_size=chunk_size, overlap=overlap)


# -------------------------------------------------------------------
# Retrieval (keyword overlap scoring)
# -------------------------------------------------------------------

def _tokenize(text: str) -> set[str]:
    """Lowercase tokenization for overlap matching."""
    return set(re.findall(r"[a-z0-9']+", text.lower()))


def retrieve_chunks(
    question: str,
    chunks: list[str],
    top_k: int = 3,
) -> list[dict]:
    """
    Retrieve the most relevant chunks for a question using keyword overlap.

    Each chunk is scored by the number of question tokens that appear in it.
    Returns the top-k chunks sorted by score descending.

    Parameters
    ----------
    question : str
        The user's question.
    chunks : list[str]
        List of text chunks.
    top_k : int
        Number of top chunks to return.

    Returns
    -------
    list[dict]
        Each dict: {"index": int, "text": str, "score": float}
    """
    if not chunks:
        return []

    q_tokens = _tokenize(question)
    if not q_tokens:
        return [{"index": i, "text": c, "score": 0.0} for i, c in enumerate(chunks[:top_k])]

    scored = []
    for i, chunk in enumerate(chunks):
        chunk_tokens = _tokenize(chunk)
        if not chunk_tokens:
            continue
        overlap = len(q_tokens & chunk_tokens)
        # Normalize by question token count for a 0–1 score
        score = overlap / len(q_tokens) if q_tokens else 0
        scored.append({"index": i, "text": chunk, "score": round(score, 4)})

    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]


# -------------------------------------------------------------------
# Q&A Generation
# -------------------------------------------------------------------

def ask_study_buddy(
    question: str,
    chunks: list[str],
    top_k: int = 3,
    language: str = "English",
) -> dict:
    """
    Ask the AI Study Buddy a question about the user's notes.

    Pipeline:
      1. Retrieve relevant chunks via keyword overlap
      2. Build a constrained prompt with the top chunks as context
      3. Call Groq API
      4. Return the answer + sources

    Parameters
    ----------
    question : str
        The user's question about their notes.
    chunks : list[str]
        Pre-computed text chunks from the user's upload.
    top_k : int
        Number of top chunks to include as context.
    language : str
        Output language.

    Returns
    -------
    dict
        {
            "answer": str,
            "sources": [{"index": int, "text": str, "score": float}],
            "error": str | None
        }
    """
    if not question.strip():
        return {"answer": "", "sources": [], "error": "Please enter a question."}

    if not chunks:
        return {"answer": "", "sources": [], "error": "No notes available. Upload notes first."}

    # 1. Retrieve relevant chunks
    sources = retrieve_chunks(question, chunks, top_k=top_k)
    if not sources or all(s["score"] == 0 for s in sources):
        # Fallback: use first few chunks even with low relevance
        sources = [{"index": i, "text": c, "score": 0.0} for i, c in enumerate(chunks[:top_k])]

    # 2. Build context from top chunks
    context_parts = []
    for s in sources:
        context_parts.append(f"[Chunk {s['index'] + 1}]\n{s['text']}")
    context = "\n\n".join(context_parts)

    # 3. Build constrained prompt
    prompt = (
        f"You are an AI Study Buddy for ExamMate. You help students understand their notes.\n"
        f"Answer in {language}.\n\n"
        f"IMPORTANT: Only answer based on the context provided below. "
        f"If the context does not contain enough information to answer the question, "
        f"say 'I cannot find this information in your notes.' "
        f"Do NOT use any external knowledge.\n\n"
        f"--- Context from user's notes ---\n{context}\n"
        f"--- End context ---\n\n"
        f"User question: {question}\n\n"
        f"Provide a clear, helpful answer based only on the context above."
    )

    # 4. Call API
    try:
        answer = _call_ai(prompt)
        return {
            "answer": answer,
            "sources": sources,
            "error": None,
        }
    except AIAPIError as exc:
        return {
            "answer": "",
            "sources": sources,
            "error": str(exc),
        }
    except Exception as exc:
        return {
            "answer": "",
            "sources": sources,
            "error": f"An unexpected error occurred: {exc}",
        }