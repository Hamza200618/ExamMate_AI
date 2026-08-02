"""
ExamMate AI — Mistake Pattern Classifier

Classifies student mistakes into three categories using rule-based
heuristics:

  1. Conceptual — The answer shows misunderstanding of core concepts
  2. Careless   — The answer is close but has minor errors (typos, units, arithmetic)
  3. Guessing   — The answer is random or unrelated to the question

Pipeline:
  - Analyse quiz results (answers JSON) from QuizResult model
  - Rule-based: compare student answers to correct answers
  - Pattern matching: look for common careless patterns (off-by-one, unit errors)
  - Return classification counts + per-question breakdown
"""

import json
import re
from collections import Counter
from typing import Optional


# ── Careless error patterns ───────────────────────────────────────
_CARELESS_PATTERNS = [
    re.compile(r"off\s+by\s+one", re.I),
    re.compile(r"\d+\.?\d*\s*[°%]?\s*(off|short|over)"),
    re.compile(r"(forgot|missed|omitted)\s+(the\s+)?(unit|sign|decimal|negative)"),
    re.compile(r"(rounding|truncation|approximation)\s+(error|mistake)"),
    re.compile(r"(typo|misspell|misread)"),
]

# ── Guessing indicators ──────────────────────────────────────────
_GUESSING_PATTERNS = [
    re.compile(r"(not sure|don't know|maybe|perhaps|random|guess)", re.I),
    re.compile(r"^[A-D]$"),  # single letter answer (pure guess on MCQ)
    re.compile(r"^(idk|i don't know|no idea|not certain)$", re.I),
]

# ── MCQ-specific patterns ────────────────────────────────────────
def _classify_mcq(student_ans: str, correct_ans: str) -> str:
    """
    Classify an MCQ answer mistake.

    Rules:
      - If blank → Guessing
      - If single letter and wrong → Guessing (50% chance pattern)
      - If answer is a near match (e.g. "B" vs "C" adjacent) → Careless
      - Otherwise → Conceptual
    """
    student = student_ans.strip().upper()
    correct = correct_ans.strip().upper()

    if not student:
        return "Guessing"

    if student == correct:
        return "Correct"

    # Single letter MCQ: adjacent options (A↔B, B↔C, C↔D) are often careless
    letters = ["A", "B", "C", "D"]
    if student in letters and correct in letters:
        si = letters.index(student) if student in letters else -1
        ci = letters.index(correct) if correct in letters else -1
        if si >= 0 and ci >= 0 and abs(si - ci) == 1:
            return "Careless"
        # Non-adjacent wrong letter → likely guessing
        return "Guessing"

    # Check for guessing indicators
    for pattern in _GUESSING_PATTERNS:
        if pattern.search(student):
            return "Guessing"

    # Check for careless patterns
    for pattern in _CARELESS_PATTERNS:
        if pattern.search(student):
            return "Careless"

    # Default: conceptual misunderstanding
    return "Conceptual"


def _classify_text_answer(student_ans: str, correct_ans: str) -> str:
    """
    Classify a text-based short answer mistake.

    Rules:
      - If empty → Guessing
      - If contains guessing keywords → Guessing
      - If >60% word overlap but not exact → Careless (close but incomplete)
      - Otherwise → Conceptual
    """
    if not student_ans or not student_ans.strip():
        return "Guessing"

    s_lower = student_ans.lower().strip()
    c_lower = correct_ans.lower().strip()

    # Guessing indicators
    for pattern in _GUESSING_PATTERNS:
        if pattern.search(s_lower):
            return "Guessing"

    # Word overlap analysis
    s_words = set(re.findall(r"[a-z']+", s_lower))
    c_words = set(re.findall(r"[a-z']+", c_lower))

    if not c_words:
        return "Conceptual"

    if s_words:
        overlap = len(s_words & c_words)
        union = len(s_words | c_words)
        jaccard = overlap / union if union > 0 else 0

        if jaccard >= 0.6:
            return "Careless"  # close but not exact
        elif jaccard >= 0.3:
            return "Conceptual"  # partial understanding
        else:
            return "Guessing"  # very little overlap
    else:
        return "Guessing"


# ── Public API ────────────────────────────────────────────────────

def classify_quiz_mistakes(answers_json: str) -> dict:
    """
    Classify all mistakes in a completed quiz.

    Parameters
    ----------
    answers_json : str
        JSON string from QuizResult.answers containing list of
        detail dicts with user_answer, correct_answer, is_correct.

    Returns
    -------
    dict
        {
            "categories": {
                "Conceptual": int,
                "Careless": int,
                "Guessing": int,
                "Correct": int,
            },
            "breakdown": [
                {
                    "index": int,
                    "question": str,
                    "category": str,
                    "user_answer": str,
                    "correct_answer": str,
                },
                ...
            ],
            "total_mistakes": int,
            "dominant_category": str,
            "advice": str,
        }
    """
    if not answers_json:
        return {
            "categories": {"Conceptual": 0, "Careless": 0, "Guessing": 0, "Correct": 0},
            "breakdown": [],
            "total_mistakes": 0,
            "dominant_category": "None",
            "advice": "No quiz data available.",
        }

    try:
        details = json.loads(answers_json) if isinstance(answers_json, str) else answers_json
    except (json.JSONDecodeError, TypeError):
        return {
            "categories": {"Conceptual": 0, "Careless": 0, "Guessing": 0, "Correct": 0},
            "breakdown": [],
            "total_mistakes": 0,
            "dominant_category": "None",
            "advice": "Could not parse quiz data.",
        }

    if not isinstance(details, list):
        return {
            "categories": {"Conceptual": 0, "Careless": 0, "Guessing": 0, "Correct": 0},
            "breakdown": [],
            "total_mistakes": 0,
            "dominant_category": "None",
            "advice": "Invalid quiz data format.",
        }

    categories: dict[str, int] = {"Conceptual": 0, "Careless": 0, "Guessing": 0, "Correct": 0}
    breakdown = []

    for detail in details:
        student = detail.get("user_answer", "")
        correct = detail.get("correct_answer", "")
        is_correct = detail.get("is_correct", False)
        question = detail.get("question", "")

        if is_correct:
            category = "Correct"
        else:
            # Determine if it's an MCQ or text answer
            options = detail.get("options", [])
            if options and len(options) == 4:
                category = _classify_mcq(student, correct)
            else:
                category = _classify_text_answer(student, correct)

        categories[category] = categories.get(category, 0) + 1
        breakdown.append({
            "index": detail.get("index", 0),
            "question": question[:100],
            "category": category,
            "user_answer": str(student)[:50],
            "correct_answer": str(correct)[:50],
        })

    total_mistakes = sum(v for k, v in categories.items() if k != "Correct")

    # Dominant mistake category
    mistake_counts = {k: v for k, v in categories.items() if k != "Correct" and v > 0}
    dominant = max(mistake_counts, key=mistake_counts.get) if mistake_counts else "None"

    # Generate advice
    advice = _generate_advice(categories)

    return {
        "categories": categories,
        "breakdown": breakdown,
        "total_mistakes": total_mistakes,
        "dominant_category": dominant,
        "advice": advice,
    }


def _generate_advice(categories: dict) -> str:
    """Generate study advice based on mistake distribution."""
    conceptual = categories.get("Conceptual", 0)
    careless = categories.get("Careless", 0)
    guessing = categories.get("Guessing", 0)
    total = conceptual + careless + guessing

    if total == 0:
        return "Excellent! No mistakes found. Keep up the great work!"

    advice_parts = []

    if conceptual > total * 0.5:
        advice_parts.append(
            "Most mistakes are conceptual. Review the core topics, "
            "study your notes again, and focus on understanding the underlying principles."
        )
    elif conceptual > 0:
        advice_parts.append(
            "Some answers show conceptual gaps. Try reviewing the relevant topics "
            "and practicing with similar questions."
        )

    if careless > total * 0.3:
        advice_parts.append(
            "Several careless errors detected. Slow down, double-check your answers, "
            "and pay attention to units, signs, and details."
        )
    elif careless > 0:
        advice_parts.append(
            "A few careless mistakes. Read questions carefully and verify your calculations."
        )

    if guessing > total * 0.3:
        advice_parts.append(
            "Some answers appear to be guesses. Take more time to eliminate wrong options "
            "and use logical reasoning even when uncertain."
        )
    elif guessing > 0:
        advice_parts.append(
            "Avoid guessing. If unsure, try to eliminate obviously wrong options first."
        )

    if not advice_parts:
        advice_parts.append(
            "Keep practicing. Review both correct and incorrect answers to reinforce learning."
        )

    return " ".join(advice_parts)


def batch_classify(all_quiz_results: list) -> dict:
    """
    Classify mistakes across multiple quiz results for aggregate analysis.

    Parameters
    ----------
    all_quiz_results : list
        List of QuizResult model instances.

    Returns
    -------
    dict
        {
            "aggregate": { "Conceptual": int, "Careless": int, "Guessing": int },
            "per_quiz": [ { "id": int, "topic": str, "categories": {...} }, ... ],
            "dominant_overall": str,
            "total_quizzes": int,
        }
    """
    aggregate: dict[str, int] = {"Conceptual": 0, "Careless": 0, "Guessing": 0}
    per_quiz = []

    for result in all_quiz_results:
        if not result.answers:
            continue
        classified = classify_quiz_mistakes(result.answers)
        cats = classified["categories"]
        for cat in ("Conceptual", "Careless", "Guessing"):
            aggregate[cat] = aggregate.get(cat, 0) + cats.get(cat, 0)

        per_quiz.append({
            "id": result.id,
            "topic": result.topic,
            "categories": cats,
            "dominant": classified["dominant_category"],
        })

    dominant = max(aggregate, key=aggregate.get) if any(aggregate.values()) else "None"

    return {
        "aggregate": aggregate,
        "per_quiz": per_quiz,
        "dominant_overall": dominant,
        "total_quizzes": len(per_quiz),
    }