"""
ExamMate AI — AI Guess Paper Generator

Core engine for dynamic topic extraction, course detection, and
AI-powered question generation. Replaces hardcoded subject lists
with Groq AI-driven analysis of uploaded documents.

No dependency on ml/predict_pattern.py — topics come from documents.
"""

import json
import re
from collections import Counter, defaultdict
from typing import Optional

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from utils.gemini_ai import _call_ai, AIAPIError
from utils.text_preprocessing import preprocess_text


# ── Course Detection ──────────────────────────────────────────────

def detect_course(texts: list[str], label: str = "lecture notes") -> dict:
    """
    Detect the course name from a set of documents using Groq AI.

    Parameters
    ----------
    texts : list[str]
        List of cleaned document texts.
    label : str
        Label for the document set (e.g. "lecture notes", "past papers").

    Returns
    -------
    dict
        {"course_name": str, "confidence": float}
    """
    if not texts:
        return {"course_name": "Unknown", "confidence": 0.0}

    combined = " ".join(texts)[:3000]
    prompt = (
        f"You are a course detection AI. Analyze the following {label} and determine "
        f"the exact course name they belong to.\n\n"
        f"Return ONLY a JSON object with these keys:\n"
        f'  - "course_name": str (the precise course title, e.g. "Communication Skills", '
        f'"Information Sciences", "Data Structures", etc.)\n'
        f'  - "confidence": float (0.0 to 1.0, how sure you are)\n\n'
        f"Do NOT include any text outside the JSON object.\n\n"
        f"--- {label.upper()} ---\n{combined}\n--- END ---"
    )

    try:
        raw = _call_ai(prompt)
        # Parse JSON
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            first_nl = cleaned.find("\n")
            if first_nl != -1:
                cleaned = cleaned[first_nl:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3].rstrip()
        result = json.loads(cleaned.strip())
        return {
            "course_name": result.get("course_name", "Unknown"),
            "confidence": min(float(result.get("confidence", 0.0)), 1.0),
        }
    except (AIAPIError, json.JSONDecodeError, Exception) as exc:
        return {"course_name": "Unknown", "confidence": 0.0}


def validate_courses(lecture_course: dict, paper_course: dict) -> dict:
    """
    Validate that lecture notes and past papers belong to the same course.

    Returns dict with:
      - valid: bool
      - error_message: str (if invalid)
      - lecture_course: str
      - paper_course: str
    """
    lec_name = lecture_course.get("course_name", "Unknown")
    paper_name = paper_course.get("course_name", "Unknown")

    # Normalize for comparison
    lec_norm = lec_name.lower().strip()
    paper_norm = paper_name.lower().strip()

    # Check if they refer to the same course
    is_same = (
        lec_norm == paper_norm
        or lec_norm in paper_norm
        or paper_norm in lec_norm
    )

    if not is_same:
        return {
            "valid": False,
            "error_message": (
                f"The uploaded lecture notes and past papers belong to different courses.\n\n"
                f"Lecture Course: {lec_name}\n"
                f"Past Paper Course: {paper_name}\n\n"
                f"Please upload files from the same course."
            ),
            "lecture_course": lec_name,
            "paper_course": paper_name,
        }

    return {
        "valid": True,
        "error_message": "",
        "lecture_course": lec_name,
        "paper_course": paper_name,
    }


# ── Dynamic Topic Extraction ─────────────────────────────────────

def extract_topics(texts: list[str]) -> list[str]:
    """
    Extract topics dynamically from document texts using Groq AI.

    Parameters
    ----------
    texts : list[str]
        List of cleaned document texts.

    Returns
    -------
    list[str]
        List of topic names found in the documents.
    """
    if not texts:
        return []

    combined = " ".join(texts)[:4000]
    prompt = (
        f"You are a topic extraction AI. Analyze the following educational content and "
        f"extract the main topics covered.\n\n"
        f"Return ONLY a valid JSON array of topic names (strings). "
        f"Extract 3 to 8 topics maximum. Be specific and use the actual topic names "
        f"found in the content.\n\n"
        f"Example output format:\n"
        f'["Communication Process", "Listening Skills", "Verbal Communication", '
        f'"Presentation Skills"]\n\n'
        f"Do NOT include any text outside the JSON array.\n\n"
        f"--- CONTENT ---\n{combined}\n--- END ---"
    )

    try:
        raw = _call_ai(prompt)
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            first_nl = cleaned.find("\n")
            if first_nl != -1:
                cleaned = cleaned[first_nl:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3].rstrip()
        topics = json.loads(cleaned.strip())
        if isinstance(topics, list) and len(topics) > 0:
            return [str(t).strip() for t in topics if str(t).strip()]
        return ["General"]
    except (AIAPIError, json.JSONDecodeError, Exception):
        return ["General"]


# ── Question Categorization ──────────────────────────────────────

def categorize_question(question: str, topics: list[str]) -> str:
    """
    Categorize a question into one of the dynamically extracted topics using Groq AI.

    Parameters
    ----------
    question : str
        The exam question text.
    topics : list[str]
        List of dynamically extracted topic names.

    Returns
    -------
    str
        The matched topic name, or "Other" if no match.
    """
    if not question or not question.strip() or not topics:
        return "Other"

    topics_str = ", ".join(topics)
    prompt = (
        f"You are a question classifier. Categorize the following exam question "
        f"into exactly ONE of these topics: {topics_str}.\n\n"
        f"Respond with ONLY the topic name, nothing else.\n\n"
        f"Question: {question[:500]}"
    )

    try:
        raw = _call_ai(prompt)
        raw = raw.strip().strip('"').strip("'")
        # Exact match
        if raw in topics:
            return raw
        # Fuzzy match
        for topic in topics:
            if topic.lower() in raw.lower() or raw.lower() in topic.lower():
                return topic
        return "Other"
    except (AIAPIError, Exception):
        return "Other"


def categorize_questions_batch(questions: list[str], topics: list[str]) -> list[dict]:
    """
    Categorize multiple questions into dynamically extracted topics.

    Parameters
    ----------
    questions : list[str]
        List of exam question texts.
    topics : list[str]
        List of dynamically extracted topic names.

    Returns
    -------
    list[dict]
        Each: {"question": str, "topic": str, "index": int}
    """
    results = []
    for i, q in enumerate(questions):
        topic = categorize_question(q, topics)
        results.append({"question": q, "topic": topic, "index": i})
    return results


# ── AI Question Generation ───────────────────────────────────────

def generate_suggested_questions(
    lecture_texts: list[str],
    topics: list[str],
    question_type: str = "long",
    count: int = 5,
) -> list[dict]:
    """
    Use Groq AI to generate suggested exam questions from lecture content.

    Parameters
    ----------
    lecture_texts : list[str]
        List of cleaned lecture texts.
    topics : list[str]
        List of dynamically extracted topics.
    question_type : str
        "long", "short", or "mcq".
    count : int
        Number of questions to generate.

    Returns
    -------
    list[dict]
        Each dict depends on question_type.
    """
    if not lecture_texts or not topics:
        return []

    combined = " ".join(lecture_texts)[:5000]
    topics_str = ", ".join(topics)

    if question_type == "long":
        prompt = (
            f"You are an expert exam question generator. Based on the following lecture "
            f"content, generate exactly {count} LONG answer questions suitable for an exam.\n\n"
            f"Topics covered: {topics_str}\n\n"
            f"Each question should be meaningful, grammatically correct, and test deep "
            f"understanding. Return ONLY a valid JSON array of objects with these keys:\n"
            f'  - "question": str\n'
            f'  - "topic": str (one of: {topics_str})\n'
            f'  - "marks": int (5, 10, or 15)\n\n'
            f"--- LECTURE CONTENT ---\n{combined}\n--- END ---"
        )
    elif question_type == "short":
        prompt = (
            f"You are an expert exam question generator. Based on the following lecture "
            f"content, generate exactly {count} SHORT answer questions suitable for an exam.\n\n"
            f"Topics covered: {topics_str}\n\n"
            f"Each question should be concise, meaningful, and test key concepts. "
            f"Return ONLY a valid JSON array of objects with these keys:\n"
            f'  - "question": str\n'
            f'  - "topic": str (one of: {topics_str})\n'
            f'  - "marks": int (2, 3, or 5)\n\n'
            f"--- LECTURE CONTENT ---\n{combined}\n--- END ---"
        )
    else:  # mcq
        prompt = (
            f"You are an expert exam question generator. Based on the following lecture "
            f"content, generate exactly {count} multiple-choice questions suitable for an exam.\n\n"
            f"Topics covered: {topics_str}\n\n"
            f"Each MCQ should be meaningful and test understanding. "
            f"Return ONLY a valid JSON array of objects with these keys:\n"
            f'  - "question": str\n'
            f'  - "options": [str, str, str, str] (4 options, A through D)\n'
            f'  - "answer": str (the correct option letter: A, B, C, or D)\n'
            f'  - "topic": str (one of: {topics_str})\n\n'
            f"--- LECTURE CONTENT ---\n{combined}\n--- END ---"
        )

    try:
        raw = _call_ai(prompt)
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            first_nl = cleaned.find("\n")
            if first_nl != -1:
                cleaned = cleaned[first_nl:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3].rstrip()
        results = json.loads(cleaned.strip())
        if isinstance(results, list):
            return results[:count]
        return []
    except (AIAPIError, json.JSONDecodeError, Exception):
        return []


def generate_ai_remark(
    lecture_count: int,
    paper_count: int,
    total_questions: int,
    confidence: float,
    topics: list[str],
) -> str:
    """
    Generate an AI Remark explaining how the Guess Paper was created.
    """
    prompt = (
        f"You are an AI assistant that explains how a Guess Paper was generated. "
        f"Write a brief, professional paragraph (3-4 sentences) explaining that this "
        f"Guess Paper was generated using:\n"
        f"  - Document analysis\n"
        f"  - Semantic similarity\n"
        f"  - TF-IDF vectorization\n"
        f"  - Cosine similarity\n"
        f"  - Historical paper frequency analysis\n"
        f"  - Groq AI\n\n"
        f"Context:\n"
        f"  - Lecture files analysed: {lecture_count}\n"
        f"  - Past papers analysed: {paper_count}\n"
        f"  - Total questions extracted: {total_questions}\n"
        f"  - Prediction confidence: {confidence}%\n"
        f"  - Topics identified: {', '.join(topics)}\n\n"
        f"Return ONLY the paragraph, no extra text."
    )

    try:
        return _call_ai(prompt)
    except (AIAPIError, Exception):
        return (
            f"This Guess Paper was generated using advanced document analysis techniques "
            f"including TF-IDF vectorization, cosine similarity for topic matching, "
            f"semantic similarity scoring via Groq AI, and historical frequency analysis "
            f"of past examination papers. The prediction confidence is {confidence}%, "
            f"based on {lecture_count} lecture file(s) and {paper_count} past paper file(s)."
        )


# ── Text Extraction Helpers ──────────────────────────────────────

def extract_texts_from_files(file_records: list) -> list[str]:
    """Extract cleaned text from a list of Upload model records."""
    texts = []
    for record in file_records:
        source = record.cleaned_text or record.extracted_text
        if source and source.strip():
            texts.append(preprocess_text(source))
    return texts


def split_into_questions(text: str) -> list[str]:
    """Split exam paper text into individual questions."""
    if not text or not text.strip():
        return []

    patterns = [
        r"(?:^|\n)\s*(?:Q(?:uestion)?\s*)?\d+[\.\)]\s+",
        r"(?:^|\n)\s*(?:Q(?:uestion)?\s*)\d+\s*[:\.\)]\s*",
        r"(?:^|\n)\s*\d+[\.\)]\s+(?:What|Explain|Define|Describe|Discuss|Calculate|Find|Solve|Prove|State|List|Name|Compare|Contrast|Outline|Summarize|Illustrate|Show|Write|Evaluate|Analyze|Identify)",
        r"(?:^|\n)\s*\([a-z]\)\s+",
    ]

    for pattern in patterns:
        parts = re.split(pattern, text)
        parts = [p.strip() for p in parts if p.strip()]
        if len(parts) >= 2:
            return parts

    return [s.strip() for s in re.split(r'(?<=[.!?])\s+', text) if len(s.strip()) > 20]


# ── Repeated Question Detection ──────────────────────────────────

def detect_repeated(
    categorized: list[dict],
    threshold: float = 0.85,
) -> list[dict]:
    """Detect repeated/similar questions using Jaccard similarity."""
    repeated = []
    seen_texts = []

    for item in categorized:
        q_text = item["question"].lower()
        q_words = set(re.findall(r"[a-z']+", q_text))
        if not q_words:
            continue

        is_repeat = False
        for seen in seen_texts:
            seen_words = set(re.findall(r"[a-z']+", seen))
            if not seen_words:
                continue
            overlap = len(q_words & seen_words)
            union = len(q_words | seen_words)
            jaccard = overlap / union if union > 0 else 0
            if jaccard >= threshold:
                is_repeat = True
                repeated.append({
                    "question": item["question"][:100],
                    "similar_to": seen[:100],
                    "similarity": round(jaccard, 3),
                    "topic": item["topic"],
                })
                break

        if not is_repeat:
            seen_texts.append(q_text)

    return repeated[:10]


# ── Surprise Topic Detection ─────────────────────────────────────

def find_surprise_topics(
    topics: list[str],
    topic_frequencies: list[dict],
    lecture_texts: list[str],
) -> list[dict]:
    """
    Identify topics strongly covered in lectures but rarely appearing
    in past papers.
    """
    if not topics or not lecture_texts:
        return []

    freq_map = {tf["topic"]: tf["frequency"] for tf in topic_frequencies}
    combined_lecture = " ".join(lecture_texts).lower()

    surprise = []
    for topic in topics:
        # Count keyword occurrences in lectures
        topic_words = topic.lower().split()
        lecture_count = sum(1 for tw in topic_words if tw in combined_lecture)
        paper_freq = freq_map.get(topic, 0)

        if lecture_count > 2 and paper_freq < 20:
            surprise.append({
                "topic": topic,
                "lecture_strength": min(lecture_count * 10, 100),
                "past_paper_frequency": paper_freq,
            })

    surprise.sort(key=lambda x: x["lecture_strength"], reverse=True)
    return surprise[:6]