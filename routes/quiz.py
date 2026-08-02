"""
ExamMate AI — Quiz System Blueprint

Provides routes for:
    - Listing available quizzes from generated content
    - Taking a quiz (timed, with MCQs loaded dynamically)
    - Submitting answers and calculating scores
    - Viewing quiz results with correct/incorrect answers

All routes require authentication.
"""

import json
from datetime import datetime

from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required

from models import db
from models.generated import GeneratedContent
from models.quiz import QuizResult
from utils.gemini_ai import grade_short_answer, AIAPIError

quiz_bp = Blueprint("quiz", __name__, url_prefix="/quiz")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _compute_weak_areas(mcqs: list[dict], user_answers: dict) -> list[str]:
    """Identify topics/questions the user answered incorrectly."""
    weak = []
    for idx, mcq in enumerate(mcqs):
        key = str(idx)
        user_ans = user_answers.get(key, "").strip().upper()
        correct = mcq.get("answer", "").strip().upper()
        if user_ans and user_ans != correct:
            # Extract a short topic from the question
            question_text = mcq.get("question", f"Question {idx + 1}")
            weak.append(question_text[:100])
    return weak


def _grade_quiz(mcqs: list[dict], user_answers: dict) -> tuple[int, list[dict]]:
    """
    Grade user answers against correct answers.

    Returns (score, detailed_results).
    detailed_results is a list of dicts with question, user_answer,
    correct_answer, is_correct, explanation.
    """
    score = 0
    details = []
    for idx, mcq in enumerate(mcqs):
        key = str(idx)
        user_ans = user_answers.get(key, "").strip()
        correct = mcq.get("answer", "").strip().upper()
        is_correct = user_ans.upper() == correct

        if is_correct:
            score += 1

        details.append({
            "index": idx,
            "question": mcq.get("question", ""),
            "options": mcq.get("options", []),
            "user_answer": user_ans,
            "correct_answer": correct,
            "is_correct": is_correct,
            "explanation": mcq.get("explanation", ""),
        })

    return score, details


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@quiz_bp.route("/")
@login_required
def index():
    """List all available quizzes (from generated content) + past results."""
    # Available quizzes: generated content that has MCQs
    available = (
        GeneratedContent.query.filter(
            GeneratedContent.user_id == current_user.id,
            GeneratedContent.mcqs.isnot(None),
            GeneratedContent.mcqs != "",
        )
        .order_by(GeneratedContent.created_at.desc())
        .all()
    )

    # Past quiz results
    past_results = (
        QuizResult.query.filter_by(user_id=current_user.id)
        .order_by(QuizResult.attempted_at.desc())
        .limit(20)
        .all()
    )

    return render_template(
        "quiz_list.html",
        page_title="Quizzes",
        available=available,
        past_results=past_results,
    )


@quiz_bp.route("/start/<int:content_id>")
@login_required
def start(content_id):
    """
    Start a new quiz session.

    Supports modes via query param:
      ?mode=standard  — timed, 60s per question (default)
      ?mode=practice  — no timer, instant feedback on each answer
      ?mode=exam      — strict timer, auto-submit on expiry
      ?mode=adaptive  — questions reordered by difficulty, correct→harder, wrong→easier
    """
    mode = request.args.get("mode", "standard")

    if mode not in ("standard", "practice", "exam", "adaptive"):
        mode = "standard"

    content = GeneratedContent.query.filter_by(
        id=content_id, user_id=current_user.id
    ).first_or_404()

    if not content.mcqs:
        flash("No MCQs found in this content. Generate MCQs first.", "warning")
        return redirect(url_for("gemini.view", upload_id=content.upload_id, content_id=content.id))

    # Parse MCQs from JSON
    try:
        mcqs = json.loads(content.mcqs) if isinstance(content.mcqs, str) else content.mcqs
    except (json.JSONDecodeError, TypeError) as exc:
        current_app.logger.error("Failed to parse MCQs for content %d: %s", content.id, exc)
        flash("Quiz data is corrupted. Please regenerate.", "error")
        return redirect(url_for("gemini.view", upload_id=content.upload_id, content_id=content.id))

    if not mcqs or not isinstance(mcqs, list):
        flash("No valid questions found.", "warning")
        return redirect(url_for("gemini.view", upload_id=content.upload_id, content_id=content.id))

    # In adaptive mode, tag each MCQ with its difficulty for JS reordering
    if mode == "adaptive":
        for mcq in mcqs:
            # If the AI included a difficulty field, use it; otherwise default to medium
            if "difficulty" not in mcq:
                mcq["difficulty"] = "medium"

    # Serialise MCQs into a safe JSON string
    mcqs_json = json.dumps(mcqs)

    topic = f"Quiz: {content.upload.file_name}" if content.upload else "Untitled Quiz"
    total_questions = len(mcqs)

    # Time limit depends on mode
    if mode == "practice":
        time_limit = 0  # no timer
    elif mode == "exam":
        time_limit = total_questions * 45  # stricter: 45 seconds per question
    else:
        time_limit = total_questions * 60  # standard / adaptive: 60 seconds

    return render_template(
        "quiz.html",
        page_title=topic,
        content_id=content.id,
        topic=topic,
        mode=mode,
        mcqs_json=mcqs_json,
        total_questions=total_questions,
        time_limit=time_limit,
    )


@quiz_bp.route("/submit", methods=["POST"])
@login_required
def submit():
    """
    Submit quiz answers, grade them, store result, return JSON.
    Expects JSON body: { content_id: int, answers: { "0": "A", "1": "C", ... }, time_taken: int }
    """
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "Invalid request body."}), 400

    content_id = data.get("content_id")
    user_answers = data.get("answers", {})
    time_taken = data.get("time_taken", 0)

    if not content_id:
        return jsonify({"error": "Missing content_id."}), 400

    content = GeneratedContent.query.filter_by(
        id=content_id, user_id=current_user.id
    ).first_or_404()

    try:
        mcqs = json.loads(content.mcqs) if isinstance(content.mcqs, str) else content.mcqs
    except (json.JSONDecodeError, TypeError):
        return jsonify({"error": "Quiz data corrupted."}), 500

    # Grade
    score, details = _grade_quiz(mcqs, user_answers)
    total = len(mcqs)
    weak_areas = _compute_weak_areas(mcqs, user_answers)

    topic = f"Quiz: {content.upload.file_name}" if content.upload else "Untitled Quiz"

    # Store result
    result = QuizResult(
        user_id=current_user.id,
        content_id=content.id,
        topic=topic,
        score=score,
        total_questions=total,
        answers=json.dumps(details),
        weak_areas=json.dumps(weak_areas) if weak_areas else None,
        time_taken=time_taken,
    )
    db.session.add(result)
    db.session.commit()

    return jsonify({
        "success": True,
        "result_id": result.id,
        "score": score,
        "total": total,
        "percentage": result.percentage,
        "passed": result.passed,
        "redirect_url": url_for("quiz.result", result_id=result.id),
    })


@quiz_bp.route("/result/<int:result_id>")
@login_required
def result(result_id):
    """Show quiz result with detailed breakdown."""
    result = QuizResult.query.filter_by(
        id=result_id, user_id=current_user.id
    ).first_or_404()

    details = []
    if result.answers:
        try:
            details = json.loads(result.answers) if isinstance(result.answers, str) else result.answers
        except (json.JSONDecodeError, TypeError):
            details = []

    weak_areas = []
    if result.weak_areas:
        try:
            weak_areas = json.loads(result.weak_areas) if isinstance(result.weak_areas, str) else result.weak_areas
        except (json.JSONDecodeError, TypeError):
            weak_areas = []

    # Recent results for sidebar
    recent_results = (
        QuizResult.query.filter_by(user_id=current_user.id)
        .order_by(QuizResult.attempted_at.desc())
        .limit(10)
        .all()
    )

    return render_template(
        "quiz_result.html",
        page_title="Quiz Results",
        result=result,
        details=details,
        weak_areas=weak_areas,
        recent_results=recent_results,
    )


@quiz_bp.route("/grade-answer", methods=["POST"])
@login_required
def grade_answer():
    """
    AJAX endpoint — grade a short answer against a reference answer.

    Expects JSON: { "student_answer": str, "reference_answer": str, "question": str }
    Returns JSON with score (0–100), feedback, strengths, weaknesses.
    """
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "Invalid request body."}), 400

    student_answer = data.get("student_answer", "").strip()
    reference_answer = data.get("reference_answer", "").strip()
    question = data.get("question", "").strip()

    if not student_answer:
        return jsonify({"error": "Student answer is required."}), 400

    if not reference_answer:
        return jsonify({"error": "Reference answer is required."}), 400

    try:
        result = grade_short_answer(
            student_answer=student_answer,
            reference_answer=reference_answer,
            question=question,
        )
        return jsonify({
            "success": True,
            "score": result.get("score", 0),
            "feedback": result.get("feedback", ""),
            "strengths": result.get("strengths", []),
            "weaknesses": result.get("weaknesses", []),
        })
    except AIAPIError as exc:
        current_app.logger.warning("Answer grading failed: %s", exc)
        return jsonify({"error": str(exc)}), 500
    except Exception as exc:
        current_app.logger.exception("Answer grading error")
        return jsonify({"error": f"Grading error: {exc}"}), 500


@quiz_bp.route("/history")
@login_required
def history():
    """Show all past quiz results."""
    results = (
        QuizResult.query.filter_by(user_id=current_user.id)
        .order_by(QuizResult.attempted_at.desc())
        .all()
    )
    return render_template(
        "quiz_result.html",
        page_title="Quiz History",
        results=results,
    )
