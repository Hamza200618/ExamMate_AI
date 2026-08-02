"""
ExamMate AI — Analytics Dashboard

Provides real-time learning analytics computed from quiz_results,
uploads, and generated content. Replaces the hardcoded placeholder
stats in the main dashboard.
"""

import json
from collections import Counter
from datetime import datetime, timedelta

from flask import Blueprint, current_app, jsonify, render_template
from flask_login import current_user, login_required

from models import db
from models.generated import GeneratedContent
from models.quiz import QuizResult
from models.upload import Upload

analytics_bp = Blueprint("analytics", __name__, url_prefix="/analytics")


# ── Helper: compute time-based labels ──────────────────────────────
def _last_7_days() -> list[str]:
    """Return abbreviated day names for the last 7 days."""
    days = []
    now = datetime.utcnow()
    for i in range(6, -1, -1):
        d = now - timedelta(days=i)
        days.append(d.strftime("%a"))
    return days


def _last_7_dates() -> list[str]:
    """Return ISO date strings for the last 7 days."""
    dates = []
    now = datetime.utcnow()
    for i in range(6, -1, -1):
        d = now - timedelta(days=i)
        dates.append(d.strftime("%Y-%m-%d"))
    return dates


# ── Main analytics page ────────────────────────────────────────────
@analytics_bp.route("/")
@login_required
def index():
    """Render the analytics dashboard with computed stats."""
    data = _compute_all_stats(current_user.id)
    return render_template(
        "analytics.html",
        page_title="Analytics",
        **data,
    )


# ── JSON endpoint for chart updates ────────────────────────────────
@analytics_bp.route("/data")
@login_required
def analytics_data():
    """Return analytics data as JSON (for frontend charts)."""
    data = _compute_all_stats(current_user.id)
    return jsonify(data)


# ── Core stats computation ─────────────────────────────────────────
import math

from ml.predictors.predict_performance import PerformancePredictor
from ml.predictors.predict_risk import RiskPredictor
from ml.utils.serialization import ModelSerializer


_performance_predictor = None
_risk_predictor = None


def _get_performance_predictor():
    """Lazy-load the performance predictor (cached after first call)."""
    global _performance_predictor
    if _performance_predictor is not None:
        return _performance_predictor

    # Check if model exists; if not, return None (will be trained on demand)
    serializer = ModelSerializer("performance")
    if not serializer.exists:
        return None

    _performance_predictor = PerformancePredictor(lazy_load=True)
    return _performance_predictor


def _compute_readiness_score(all_results: list) -> dict:
    """
    Compute an Exam Readiness Score (0–100) from four weighted dimensions.

    Formula:
      - Accuracy  (40%)  — average quiz score percentage
      - Consistency (25%) — inverse of score variance (lower variance = better)
      - Weak Topics (20%) — fewer unique weak areas = higher score
      - Time Management (15%) — proportion of quizzes completed within expected time

    Returns dict with score, level, and breakdown.
    """
    if not all_results:
        return {
            "score": 0,
            "level": "Not Ready",
            "level_class": "readiness-none",
            "breakdown": {
                "accuracy_score": 0,
                "consistency_score": 0,
                "weak_topics_score": 0,
                "time_management_score": 0,
            },
        }

    total = len(all_results)

    # ── 1. Accuracy (40%) ──────────────────────────────────────────
    total_questions = sum(r.total_questions for r in all_results)
    total_correct = sum(r.score for r in all_results)
    avg_score = (total_correct / total_questions * 100) if total_questions > 0 else 0
    accuracy_score = min(avg_score / 100, 1.0)

    # ── 2. Consistency (25%) ───────────────────────────────────────
    if total >= 2:
        scores = [r.percentage for r in all_results]
        mean_score = sum(scores) / len(scores)
        variance = sum((s - mean_score) ** 2 for s in scores) / len(scores)
        # Normalise: max possible variance for 0–100 scores is 2500
        consistency_raw = 1.0 - (variance / 2500.0)
        consistency_score = max(0.0, min(consistency_raw, 1.0))
    else:
        consistency_score = 0.5  # neutral for single quiz

    # ── 3. Weak Topics (20%) ────────────────────────────────────────
    all_weak_areas = set()
    for r in all_results:
        if r.weak_areas:
            try:
                areas = json.loads(r.weak_areas) if isinstance(r.weak_areas, str) else r.weak_areas
                if isinstance(areas, list):
                    all_weak_areas.update(areas)
            except (json.JSONDecodeError, TypeError):
                pass

    unique_weak_count = len(all_weak_areas)
    # Score drops from 1.0 (0 weak areas) toward 0.0 (15+ weak areas)
    weak_topics_score = max(0.0, 1.0 - (unique_weak_count / 15.0))

    # ── 4. Time Management (15%) ────────────────────────────────────
    on_time_count = 0
    for r in all_results:
        if r.time_taken is not None and r.total_questions > 0:
            expected = r.total_questions * 60  # 60 seconds per question
            if r.time_taken <= expected:
                on_time_count += 1
    time_management_score = on_time_count / total if total > 0 else 0

    # ── Composite ────────────────────────────────────────────────────
    readiness = (
        accuracy_score * 0.40
        + consistency_score * 0.25
        + weak_topics_score * 0.20
        + time_management_score * 0.15
    ) * 100

    readiness = round(min(max(readiness, 0), 100), 1)

    # Level classifications
    if readiness >= 80:
        level = "Exam Ready"
        level_class = "readiness-high"
    elif readiness >= 60:
        level = "Nearly Ready"
        level_class = "readiness-medium"
    elif readiness >= 35:
        level = "Needs Work"
        level_class = "readiness-low"
    else:
        level = "Not Ready"
        level_class = "readiness-none"

    return {
        "score": readiness,
        "level": level,
        "level_class": level_class,
        "breakdown": {
            "accuracy_score": round(accuracy_score * 100, 1),
            "consistency_score": round(consistency_score * 100, 1),
            "weak_topics_score": round(weak_topics_score * 100, 1),
            "time_management_score": round(time_management_score * 100, 1),
        },
    }


# ── ML Exam Performance Prediction ─────────────────────────────────
def _get_risk_predictor():
    """Lazy-load the risk predictor (cached after first call)."""
    global _risk_predictor
    if _risk_predictor is not None:
        return _risk_predictor
    serializer = ModelSerializer("risk")
    if not serializer.exists:
        return None
    _risk_predictor = RiskPredictor(lazy_load=True)
    return _risk_predictor


def _compute_risk_prediction(all_results: list, user_id: int) -> dict:
    """Predict student risk level using ML model."""
    default = {"risk_level": "Unknown", "confidence": 0.0, "recommendation": "", "model_ready": False}
    if not all_results:
        return default
    try:
        predictor = _get_risk_predictor()
        if predictor is None:
            return {**default, "model_ready": False, "message": "Run risk model training first."}
        result = predictor.predict_for_user(all_results)
        result["model_ready"] = True
        return result
    except Exception as exc:
        current_app.logger.warning("ML risk prediction failed: %s", exc)
        return {**default, "error": str(exc)[:100]}


def _compute_ml_performance_prediction(all_results: list, user_id: int) -> dict:
    """
    Predict exam readiness using the ML performance model.

    Uses GradientBoostingRegressor trained on 16 quiz performance features.
    Falls back to heuristic-based estimation if model is not trained yet.

    Returns dict with readiness, predicted_marks, predicted_grade, confidence.
    """
    default = {
        "readiness": 0.0,
        "predicted_marks": 0,
        "predicted_grade": "N/A",
        "confidence": 0.0,
        "model_ready": False,
    }

    if not all_results:
        return default

    try:
        predictor = _get_performance_predictor()

        if predictor is None:
            return {
                "readiness": 0.0,
                "predicted_marks": 0,
                "predicted_grade": "N/A",
                "confidence": 0.0,
                "model_ready": False,
                "message": "Run ML training to activate predictions.",
            }

        result = predictor.predict_for_user(all_results)
        result["model_ready"] = True
        return result

    except Exception as exc:
        current_app.logger.warning("ML performance prediction failed: %s", exc)
        return {**default, "error": str(exc)[:100], "model_ready": False}


# ── Core stats computation ─────────────────────────────────────────
def _compute_all_stats(user_id: int) -> dict:
    """Compute all analytics stats for a given user."""

    # 1. All quiz results for this user
    all_results = (
        QuizResult.query.filter_by(user_id=user_id)
        .order_by(QuizResult.attempted_at.asc())
        .all()
    )

    total_quizzes = len(all_results)

    # 2. Aggregate stats
    total_questions = sum(r.total_questions for r in all_results)
    total_correct = sum(r.score for r in all_results)
    avg_score = round(total_correct / total_questions * 100, 1) if total_questions > 0 else 0
    total_time = sum(r.time_taken or 0 for r in all_results)
    avg_time_per_quiz = round(total_time / total_quizzes, 1) if total_quizzes > 0 else 0

    # 3. Streak: count consecutive days with at least one quiz
    quiz_dates = sorted({r.attempted_at.date() for r in all_results})
    streak = _compute_streak(quiz_dates)

    # 4. Score trend (last 10 quizzes)
    recent_results = list(reversed(all_results))[:10]
    score_trend_labels = []
    score_trend_data = []
    for r in reversed(recent_results):  # chronological
        score_trend_labels.append(r.attempted_at.strftime("%b %d"))
        score_trend_data.append(r.percentage)

    # 5. Weekly activity (last 7 days)
    week_dates = _last_7_dates()
    week_labels = _last_7_days()
    weekly_activity = []
    for date_str in week_dates:
        count = sum(
            1 for r in all_results
            if r.attempted_at.strftime("%Y-%m-%d") == date_str
        )
        weekly_activity.append(count)

    # 6. Progress over time (cumulative correct vs total)
    cumulative_labels = []
    cumulative_correct = []
    cumulative_total = []
    cum_correct = 0
    cum_total = 0
    for r in all_results:
        cum_correct += r.score
        cum_total += r.total_questions
        cumulative_labels.append(r.attempted_at.strftime("%b %d"))
        cumulative_correct.append(cum_correct)
        cumulative_total.append(cum_total)

    # 7. Weak areas from quiz results
    all_weak_areas = []
    for r in all_results:
        if r.weak_areas:
            try:
                areas = json.loads(r.weak_areas) if isinstance(r.weak_areas, str) else r.weak_areas
                if isinstance(areas, list):
                    all_weak_areas.extend(areas)
            except (json.JSONDecodeError, TypeError):
                pass

    # Count weak areas frequency
    weak_counter = Counter(all_weak_areas)
    weak_topics = [
        {"name": topic, "count": count}
        for topic, count in weak_counter.most_common(10)
    ]

    # 8. Topic mastery: subjects where user scored well vs poorly
    topic_scores: dict[str, list[float]] = {}
    for r in all_results:
        if r.topic:
            if r.topic not in topic_scores:
                topic_scores[r.topic] = []
            topic_scores[r.topic].append(r.percentage)

    mastery_topics = [
        {
            "name": topic,
            "avg_score": round(sum(scores) / len(scores), 1),
            "attempts": len(scores),
        }
        for topic, scores in topic_scores.items()
    ]
    mastery_topics.sort(key=lambda x: x["avg_score"])

    # 9. Total uploads
    total_uploads = Upload.query.filter_by(user_id=user_id).count()

    # 10. Recent quiz history (last 5)
    recent_quizzes = (
        QuizResult.query.filter_by(user_id=user_id)
        .order_by(QuizResult.attempted_at.desc())
        .limit(5)
        .all()
    )

    quiz_history = [
        {
            "id": r.id,
            "topic": r.topic,
            "score": r.score,
            "total": r.total_questions,
            "percentage": r.percentage,
            "passed": r.passed,
            "date": r.attempted_at.strftime("%b %d, %Y"),
            "time": r.attempted_at.strftime("%I:%M %p"),
        }
        for r in recent_quizzes
    ]

    # 11. Readiness score
    readiness = _compute_readiness_score(all_results)

    # 12. Radar chart data (topic-wise strength/weakness)
    radar_data = _compute_radar_data(mastery_topics)

    # 13. Summary comprehension score
    comprehension = _compute_comprehension_score(all_results, user_id)

    # 14. Personalized recommendations
    recommendations = _generate_recommendations(
        total_quizzes, avg_score, weak_topics, streak, readiness, len(all_weak_areas)
    )

    # 15. Exam Performance Prediction (ML)
    ml_prediction = _compute_ml_performance_prediction(all_results, user_id)

    # 16. Student Risk Prediction (ML)
    risk_prediction = _compute_risk_prediction(all_results, user_id)

    # 17. Distribution of scores
    score_brackets = {"0-25%": 0, "25-50%": 0, "50-75%": 0, "75-100%": 0}
    for r in all_results:
        pct = r.percentage
        if pct < 25:
            score_brackets["0-25%"] += 1
        elif pct < 50:
            score_brackets["25-50%"] += 1
        elif pct < 75:
            score_brackets["50-75%"] += 1
        else:
            score_brackets["75-100%"] += 1

    return {
        "total_quizzes": total_quizzes,
        "total_questions": total_questions,
        "total_correct": total_correct,
        "avg_score": avg_score,
        "total_time_min": round(total_time / 60, 1),
        "avg_time_per_quiz_min": round(avg_time_per_quiz / 60, 1) if avg_time_per_quiz else 0,
        "streak_days": streak,
        "total_uploads": total_uploads,
        "score_trend_labels": json.dumps(score_trend_labels),
        "score_trend_data": json.dumps(score_trend_data),
        "weekly_labels": json.dumps(week_labels),
        "weekly_activity": json.dumps(weekly_activity),
        "cumulative_labels": json.dumps(cumulative_labels),
        "cumulative_correct": json.dumps(cumulative_correct),
        "cumulative_total": json.dumps(cumulative_total),
        "weak_topics": weak_topics[:8],
        "mastery_topics": mastery_topics,
        "quiz_history": quiz_history,
        "recommendations": recommendations,
        "score_brackets": score_brackets,
        "chart_labels_7": week_labels,
        "readiness_score": readiness["score"],
        "readiness_level": readiness["level"],
        "readiness_level_class": readiness["level_class"],
        "readiness_breakdown": readiness["breakdown"],
        "radar_labels": radar_data["labels"],
        "radar_scores": radar_data["scores"],
        "comprehension_score": comprehension["score"],
        "comprehension_level": comprehension["level"],
        "comprehension_breakdown": comprehension["breakdown"],
        "ml_prediction": ml_prediction,
        "risk_prediction": risk_prediction,
    }


# ── Helpers ────────────────────────────────────────────────────────

def _compute_radar_data(mastery_topics: list) -> dict:
    """
    Build topic-wise strength/weakness data for a radar chart.

    Takes the existing mastery_topics list (avg_score per topic) and
    formats it for Chart.js radar visualization. Topics with avg_score
    >= 60 are considered strengths, < 60 are weaknesses.

    Returns dict with:
      - labels: list of topic names (max 6)
      - scores: list of avg_score values
    """
    if not mastery_topics:
        return {"labels": [], "scores": []}

    # Sort by score descending, take top 6 for readability
    sorted_topics = sorted(mastery_topics, key=lambda x: x["avg_score"], reverse=True)
    top = sorted_topics[:6]

    labels = [t["name"][:40] for t in top]  # truncate long names
    scores = [t["avg_score"] for t in top]

    return {"labels": labels, "scores": scores}


def _compute_comprehension_score(all_results: list, user_id: int) -> dict:
    """
    Measure how well the user comprehends summarized content.

    Logic:
      1. For each quiz result, check if the associated GeneratedContent
         has a summary.
      2. If a summary exists, the quiz was taken on AI-generated content
         that included a summary — this indicates the user is engaging
         with summarized material.
      3. Comprehension = average score on quizzes that have associated
         summary content, weighted by the number of such quizzes.

    Returns dict with score (0–100), level, and breakdown.
    """
    if not all_results:
        return {
            "score": 0,
            "level": "No Data",
            "breakdown": {"quizzes_with_summary": 0, "total_quizzes": 0, "avg_score_on_summary": 0},
        }

    total = len(all_results)
    summary_quiz_scores = []

    for r in all_results:
        if r.content_id:
            content = GeneratedContent.query.filter_by(
                id=r.content_id, user_id=user_id
            ).first()
            if content and content.summary:
                summary_quiz_scores.append(r.percentage)

    quizzes_with_summary = len(summary_quiz_scores)

    if quizzes_with_summary == 0:
        # Fallback: use all quiz results as a general comprehension measure
        avg_all = sum(r.percentage for r in all_results) / total
        return {
            "score": round(avg_all, 1),
            "level": "General",
            "breakdown": {
                "quizzes_with_summary": 0,
                "total_quizzes": total,
                "avg_score_on_summary": round(avg_all, 1),
                "note": "No summary-linked quizzes found. Showing overall average.",
            },
        }

    avg_summary_score = sum(summary_quiz_scores) / quizzes_with_summary

    # Level based on comprehension score
    if avg_summary_score >= 80:
        level = "Excellent"
    elif avg_summary_score >= 60:
        level = "Good"
    elif avg_summary_score >= 40:
        level = "Fair"
    else:
        level = "Needs Improvement"

    return {
        "score": round(avg_summary_score, 1),
        "level": level,
        "breakdown": {
            "quizzes_with_summary": quizzes_with_summary,
            "total_quizzes": total,
            "avg_score_on_summary": round(avg_summary_score, 1),
        },
    }


def _compute_streak(dates: list) -> int:
    """Compute current consecutive-day streak of quiz activity."""
    if not dates:
        return 0
    streak = 1
    today = datetime.utcnow().date()
    # Check if today or yesterday has activity (current streak)
    if dates[-1] != today and dates[-1] != today - timedelta(days=1):
        return 0
    for i in range(len(dates) - 1, 0, -1):
        diff = (dates[i] - dates[i - 1]).days
        if diff == 1:
            streak += 1
        elif diff == 0:
            continue
        else:
            break
    return streak


def _generate_recommendations(
    total_quizzes: int,
    avg_score: float,
    weak_topics: list,
    streak: int,
    readiness: dict | None = None,
    weak_area_count: int = 0,
) -> list[dict]:
    """Generate personalised study recommendations."""
    recs = []

    if total_quizzes == 0:
        recs.append({
            "icon": "bi-flag",
            "title": "Start Your First Quiz",
            "description": "Upload notes and generate AI quizzes to begin tracking your progress.",
            "action": "Take a Quiz",
            "url": "/quiz/",
        })
        return recs

    # Readiness-based primary recommendation
    if readiness:
        rs = readiness["score"]
        if rs < 35:
            recs.append({
                "icon": "bi-exclamation-triangle",
                "title": f"Readiness: {rs}% — Needs Improvement",
                "description": "Focus on building consistent study habits. Review weak topics and retake quizzes.",
                "action": "Review Weak Areas",
                "url": "/analytics/",
            })
        elif rs < 60:
            recs.append({
                "icon": "bi-arrow-up-circle",
                "title": f"Readiness: {rs}% — Making Progress",
                "description": f"Your average score is {avg_score}%. Keep practicing to improve consistency and reduce weak areas.",
                "action": "Practice More",
                "url": "/quiz/",
            })
        elif rs < 80:
            recs.append({
                "icon": "bi-star-half",
                "title": f"Readiness: {rs}% — Almost There!",
                "description": f"You're close to being exam-ready. Focus on the remaining weak areas to push higher.",
                "action": "Target Weak Areas",
                "url": "/analytics/",
            })
        else:
            recs.append({
                "icon": "bi-award",
                "title": f"Readiness: {rs}% — Exam Ready!",
                "description": "Excellent preparation! Maintain your momentum with regular review sessions.",
                "action": "Take a Challenge Quiz",
                "url": "/quiz/",
            })

    if avg_score < 50:
        recs.append({
            "icon": "bi-book",
            "title": "Review Core Concepts",
            "description": f"Your average score is {avg_score}%. Try reviewing your notes before retaking quizzes.",
            "action": "Review Notes",
            "url": "/upload/",
        })

    elif avg_score < 75:
        recs.append({
            "icon": "bi-arrow-up-circle",
            "title": "Focus on Weak Areas",
            "description": f"Your average score is {avg_score}%. Keep practicing to improve!",
            "action": "Practice More",
            "url": "/quiz/",
        })

    else:
        recs.append({
            "icon": "bi-star",
            "title": "Excellent Performance!",
            "description": f"Your average score of {avg_score}% shows strong understanding. Challenge yourself with new topics.",
            "action": "Try New Topics",
            "url": "/upload/",
        })

    if weak_topics:
        weak_names = [t["name"][:60] for t in weak_topics[:3]]
        recs.append({
            "icon": "bi-exclamation-triangle",
            "title": "Topics Needing Attention",
            "description": f"Focus on: {', '.join(weak_names)}",
            "action": "View Details",
            "url": "/analytics/",
        })

    if streak >= 3:
        recs.append({
            "icon": "bi-fire",
            "title": f"{streak}-Day Study Streak!",
            "description": "You're building great momentum. Keep the streak alive!",
            "action": "Keep Going",
            "url": "/quiz/",
        })
    else:
        recs.append({
            "icon": "bi-calendar-check",
            "title": "Build a Study Routine",
            "description": "Try taking at least one quiz daily to build a consistent habit.",
            "action": "Start Today",
            "url": "/quiz/",
        })

    if total_quizzes >= 5:
        recs.append({
            "icon": "bi-graph-up",
            "title": "Track Your Progress",
            "description": f"You've completed {total_quizzes} quizzes. Review your analytics to identify patterns.",
            "action": "View Analytics",
            "url": "/analytics/",
        })

    return recs[:5]
