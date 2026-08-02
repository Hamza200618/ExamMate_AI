"""
ExamMate AI — AI Guess Paper Generator (Analysis Orchestrator)

Orchestrates the full Guess Paper generation pipeline using the
guess_paper_generator module. Handles course detection, validation,
dynamic topic extraction, TF-IDF analysis, and AI question generation.

This module replaces the old hardcoded subject-list approach with
fully dynamic extraction from uploaded documents.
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
from utils.guess_paper_generator import (
    detect_course,
    validate_courses,
    extract_topics,
    categorize_questions_batch,
    generate_suggested_questions,
    generate_ai_remark,
    extract_texts_from_files,
    split_into_questions,
    detect_repeated,
    find_surprise_topics,
)


def analyze_papers(
    lecture_texts: list[str],
    past_paper_texts: list[str],
    lecture_records: list = None,
    past_paper_records: list = None,
) -> dict:
    """
    Perform full Guess Paper analysis with dynamic topic extraction
    and course validation.

    Parameters
    ----------
    lecture_texts : list[str]
        Cleaned text from lecture notes.
    past_paper_texts : list[str]
        Cleaned text from past exam papers.
    lecture_records : list, optional
        Upload model instances for lectures (for file names).
    past_paper_records : list, optional
        Upload model instances for past papers.

    Returns
    -------
    dict
        Full Guess Paper report with course validation, dynamic topics,
        AI-generated questions, and analysis results.
    """
    # ── Step 1: Course Detection ──────────────────────────────────
    lecture_course = detect_course(lecture_texts, "lecture notes")
    paper_course = detect_course(past_paper_texts, "past papers")

    course_validation = validate_courses(lecture_course, paper_course)

    if not course_validation["valid"]:
        return _course_mismatch_report(course_validation)

    detected_course = course_validation["lecture_course"]

    # ── Step 2: Dynamic Topic Extraction ──────────────────────────
    all_texts = lecture_texts + past_paper_texts
    topics = extract_topics(all_texts)

    # ── Step 3: Split past papers into questions ──────────────────
    all_questions = []
    for ppt in past_paper_texts:
        all_questions.extend(split_into_questions(ppt))

    # Deduplicate
    seen = set()
    unique_questions = []
    for q in all_questions:
        key = q.lower().strip()[:100]
        if key not in seen:
            seen.add(key)
            unique_questions.append(q)

    if not unique_questions:
        return _empty_report(detected_course, "No questions could be extracted from past papers.")

    # ── Step 4: Categorize questions into dynamic topics ──────────
    categorized = categorize_questions_batch(unique_questions, topics)

    # ── Step 5: Topic frequency analysis ─────────────────────────
    topic_counts = Counter(q["topic"] for q in categorized)
    total_questions = len(categorized)

    topic_frequencies = []
    for topic, count in topic_counts.most_common():
        topic_frequencies.append({
            "topic": topic,
            "count": count,
            "frequency": round(count / total_questions * 100, 1) if total_questions > 0 else 0,
        })

    # ── Step 6: TF-IDF + cosine similarity ───────────────────────
    similarity_scores = []
    if lecture_texts and categorized:
        all_texts_tfidf = []
        all_texts_tfidf.extend(lecture_texts)
        question_texts = [q["question"] for q in categorized]
        all_texts_tfidf.extend(question_texts)

        if len(all_texts_tfidf) >= 2:
            vectorizer = TfidfVectorizer(max_features=1000, stop_words="english")
            try:
                tfidf_matrix = vectorizer.fit_transform(all_texts_tfidf)
                lecture_vectors = tfidf_matrix[:len(lecture_texts)]
                question_vectors = tfidf_matrix[len(lecture_texts):]

                sim_matrix = cosine_similarity(question_vectors, lecture_vectors)
                for i, q in enumerate(categorized):
                    avg_sim = float(np.mean(sim_matrix[i])) if sim_matrix.shape[1] > 0 else 0
                    similarity_scores.append({
                        "index": q["index"],
                        "question": q["question"][:100],
                        "topic": q["topic"],
                        "similarity": round(avg_sim, 4),
                    })
            except Exception:
                similarity_scores = []

    # ── Step 7: Topic probability ────────────────────────────────
    # Compute topic probability from lecture frequency + similarity
    topic_probabilities = _compute_topic_probabilities(
        topics, topic_frequencies, similarity_scores, lecture_texts
    )

    # ── Step 8: Repeated question detection ──────────────────────
    repeated_questions = detect_repeated(categorized)

    # ── Step 9: Confidence score ─────────────────────────────────
    confidence = _compute_confidence(topic_frequencies, similarity_scores, len(lecture_texts))

    # ── Step 10: Surprise topics ─────────────────────────────────
    surprise_topics = find_surprise_topics(topics, topic_frequencies, lecture_texts)

    # ── Step 11: AI Question Generation ──────────────────────────
    suggested_long = generate_suggested_questions(lecture_texts, topics, "long", 5)
    suggested_short = generate_suggested_questions(lecture_texts, topics, "short", 5)
    suggested_mcqs = generate_suggested_questions(lecture_texts, topics, "mcq", 5)

    # ── Step 12: AI-powered matched important questions ──────────
    suggested = _generate_matched_questions(categorized, similarity_scores, topic_probabilities)

    # ── Step 13: AI Remark ──────────────────────────────────────
    ai_remark = generate_ai_remark(
        len(lecture_texts), len(past_paper_texts),
        total_questions, confidence["overall"], topics,
    )

    # ── Build chart data (dynamic topics only) ───────────────────
    chart_labels = [t["topic"] for t in topic_frequencies]
    chart_data = [t["frequency"] for t in topic_frequencies]
    chart_colors = [
        "#22d3ee", "#a78bfa", "#fbbf24", "#22c55e",
        "#fb7185", "#94a3b8", "#6366f1", "#fb923c",
    ]

    return {
        "detected_course": detected_course,
        "lecture_course": course_validation["lecture_course"],
        "paper_course": course_validation["paper_course"],
        "course_valid": True,
        "detected_topics": topics,
        "total_lectures": len(lecture_texts),
        "total_past_papers": len(past_paper_texts),
        "total_questions_extracted": total_questions,
        "topic_frequencies": topic_frequencies,
        "topic_probabilities": topic_probabilities,
        "similarity_scores": similarity_scores[:20],
        "repeated_questions": repeated_questions,
        "suggested_questions": suggested,
        "suggested_long_questions": suggested_long,
        "suggested_short_questions": suggested_short,
        "suggested_mcqs": suggested_mcqs,
        "surprise_topics": surprise_topics,
        "confidence_score": confidence,
        "ai_remark": ai_remark,
        "chart_labels": chart_labels,
        "chart_data": chart_data,
        "chart_colors": chart_colors[:len(chart_labels)] if chart_labels else [],
    }


# ── Internal Helpers ─────────────────────────────────────────────

def _compute_topic_probabilities(
    topics: list[str],
    topic_frequencies: list[dict],
    similarity_scores: list[dict],
    lecture_texts: list[str],
) -> list[dict]:
    """Compute topic probabilities from frequency + similarity + lecture coverage."""
    freq_map = {tf["topic"]: tf["frequency"] for tf in topic_frequencies}
    sim_map = defaultdict(list)
    for s in similarity_scores:
        sim_map[s["topic"]].append(s["similarity"])

    combined_lecture = " ".join(lecture_texts).lower() if lecture_texts else ""

    probabilities = []
    for topic in topics:
        freq = freq_map.get(topic, 0)
        avg_sim = np.mean(sim_map.get(topic, [0.3])) if sim_map.get(topic) else 0.3

        # Lecture coverage: how many topic keywords appear in lectures
        topic_words = topic.lower().split()
        coverage = sum(1 for tw in topic_words if tw in combined_lecture)
        coverage_factor = min(coverage / max(len(topic_words), 1), 1.0)

        # Composite probability
        prob = round(
            (freq * 0.3 + avg_sim * 100 * 0.3 + coverage_factor * 100 * 0.4), 1
        )
        prob = min(prob, 100)

        status = "High" if prob > 30 else "Medium" if prob > 15 else "Low"

        probabilities.append({
            "category": topic,
            "probability": prob,
            "status": status,
        })

    probabilities.sort(key=lambda x: x["probability"], reverse=True)
    return probabilities


def _compute_confidence(
    topic_frequencies: list[dict],
    similarity_scores: list[dict],
    num_lectures: int,
) -> dict:
    """Compute overall and per-topic confidence scores."""
    if not topic_frequencies:
        return {"overall": 0, "per_topic": []}

    lecture_factor = min(num_lectures / 10, 1.0)
    question_factor = min(sum(t["count"] for t in topic_frequencies) / 50, 1.0)

    sim_factor = 0.5
    if similarity_scores:
        avg_sim = np.mean([s["similarity"] for s in similarity_scores])
        sim_factor = min(avg_sim * 2, 1.0)

    overall = round(
        (lecture_factor * 0.3 + question_factor * 0.3 + sim_factor * 0.4) * 100, 1
    )

    per_topic = []
    for tf in topic_frequencies:
        topic_name = tf["topic"]
        freq = tf["frequency"] / 100
        topic_sims = [s["similarity"] for s in similarity_scores if s["topic"] == topic_name]
        avg_topic_sim = np.mean(topic_sims) if topic_sims else 0.3
        topic_conf = round(
            (lecture_factor * 0.3 + freq * 0.3 + avg_topic_sim * 0.4) * 100, 1
        )
        per_topic.append({"topic": topic_name, "confidence": topic_conf})

    return {"overall": overall, "per_topic": per_topic}


def _generate_matched_questions(
    categorized: list[dict],
    similarity_scores: list[dict],
    topic_probabilities: list[dict],
) -> list[dict]:
    """Generate matched important questions from high-probability topics."""
    high_topics = [tp for tp in topic_probabilities if tp["probability"] > 15]
    suggested = []

    sim_map = {s["index"]: s["similarity"] for s in similarity_scores}

    for ht in high_topics:
        topic = ht["category"]
        topic_questions = [q for q in categorized if q["topic"] == topic]
        if not topic_questions:
            continue

        # Prefer questions with lower similarity (less covered = more important)
        topic_questions.sort(key=lambda q: sim_map.get(q["index"], 0.5))
        selected = topic_questions[0] if topic_questions else None
        if selected:
            suggested.append({
                "question": selected["question"][:120],
                "topic": selected["topic"],
                "probability": ht["probability"],
                "reason": f"High-probability topic ({ht['probability']}%) with limited lecture coverage",
            })

    return suggested[:8]


def _course_mismatch_report(validation: dict) -> dict:
    """Return a report indicating course mismatch."""
    return {
        "error": validation["error_message"],
        "course_valid": False,
        "lecture_course": validation["lecture_course"],
        "paper_course": validation["paper_course"],
        "detected_course": "Mismatch",
        "detected_topics": [],
        "total_lectures": 0,
        "total_past_papers": 0,
        "total_questions_extracted": 0,
        "topic_frequencies": [],
        "topic_probabilities": [],
        "similarity_scores": [],
        "repeated_questions": [],
        "suggested_questions": [],
        "suggested_long_questions": [],
        "suggested_short_questions": [],
        "suggested_mcqs": [],
        "surprise_topics": [],
        "confidence_score": {"overall": 0, "per_topic": []},
        "ai_remark": "",
        "chart_labels": [],
        "chart_data": [],
        "chart_colors": [],
    }


def _empty_report(course: str, reason: str) -> dict:
    """Return an empty report with an error message."""
    return {
        "error": reason,
        "course_valid": True,
        "detected_course": course,
        "detected_topics": [],
        "total_lectures": 0,
        "total_past_papers": 0,
        "total_questions_extracted": 0,
        "topic_frequencies": [],
        "topic_probabilities": [],
        "similarity_scores": [],
        "repeated_questions": [],
        "suggested_questions": [],
        "suggested_long_questions": [],
        "suggested_short_questions": [],
        "suggested_mcqs": [],
        "surprise_topics": [],
        "confidence_score": {"overall": 0, "per_topic": []},
        "ai_remark": "",
        "chart_labels": [],
        "chart_data": [],
        "chart_colors": [],
    }