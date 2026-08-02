import json
from collections import defaultdict
from datetime import datetime, timedelta

from flask import Blueprint, current_app, render_template
from flask_login import current_user, login_required

from models.generated import GeneratedContent
from models.quiz import QuizResult
from models.upload import Upload

dashboard_bp = Blueprint("dashboard", __name__)


def _last_7_days() -> list[str]:
    """Return list of day-of-week abbreviations for the last 7 days."""
    return [
        (datetime.now() - timedelta(days=i)).strftime("%a")
        for i in range(6, -1, -1)
    ]


def _upload_count() -> int:
    return Upload.query.filter_by(user_id=current_user.id).count()


def _quiz_stats() -> dict:
    """Aggregate quiz results into dashboard stat values."""
    results = (
        QuizResult.query.filter_by(user_id=current_user.id)
        .order_by(QuizResult.attempted_at.desc())
        .all()
    )

    total_quizzes = len(results)
    if total_quizzes == 0:
        return {
            "quizzes_taken": 0,
            "avg_score": 0,
            "study_hours": 0,
            "streak_days": 0,
            "accuracy_trend": [0] * 7,
            "weekly_activity": [0] * 7,
        }

    avg_score = round(sum(r.percentage for r in results) / total_quizzes, 1)

    # Estimate study hours: each upload ≈ 0.5h, each quiz ≈ 0.25h
    uploads = _upload_count()
    study_hours = round(uploads * 0.5 + total_quizzes * 0.25, 1)

    # Streak: count consecutive days with quiz attempts going back
    attempt_dates = sorted(
        set(r.attempted_at.date() for r in results), reverse=True
    )
    streak = 0
    today = datetime.now().date()
    for i, d in enumerate(attempt_dates):
        if (today - d).days == i:
            streak += 1
        else:
            # Also count if today has no quiz but yesterday does
            if i == 0 and (today - d).days > 1:
                break
            if (today - d).days == i + 1 and i > 0:
                streak += 1
            else:
                break

    # Accuracy trend: average score per day for last 7 days
    today_dt = datetime.now().date()
    daily_scores: dict[str, list[float]] = defaultdict(list)
    for r in results:
        days_ago = (today_dt - r.attempted_at.date()).days
        if 0 <= days_ago < 7:
            daily_scores[r.attempted_at.strftime("%a")].append(r.percentage)

    accuracy_trend = []
    for day_label in _last_7_days():
        scores = daily_scores.get(day_label, [])
        accuracy_trend.append(round(sum(scores) / len(scores), 1) if scores else 0)

    # Weekly activity: quiz count per day for last 7 days
    daily_counts: dict[str, int] = defaultdict(int)
    for r in results:
        days_ago = (today_dt - r.attempted_at.date()).days
        if 0 <= days_ago < 7:
            daily_counts[r.attempted_at.strftime("%a")] += 1

    weekly_activity = [daily_counts.get(day, 0) for day in _last_7_days()]

    return {
        "quizzes_taken": total_quizzes,
        "avg_score": avg_score,
        "study_hours": study_hours,
        "streak_days": streak,
        "accuracy_trend": accuracy_trend,
        "weekly_activity": weekly_activity,
    }


def _weak_topics() -> list[dict]:
    """Extract weak topics from recent quiz results."""
    results = (
        QuizResult.query.filter_by(user_id=current_user.id)
        .filter(QuizResult.weak_areas.isnot(None))
        .order_by(QuizResult.attempted_at.desc())
        .limit(10)
        .all()
    )

    # Collect all weak area question texts, count frequency
    weak_counts: dict[str, int] = {}
    for r in results:
        try:
            areas = json.loads(r.weak_areas) if r.weak_areas else []
        except (json.JSONDecodeError, TypeError):
            areas = []
        for area in areas:
            # Truncate long question text for display
            short = area[:60] if len(area) > 60 else area
            weak_counts[short] = weak_counts.get(short, 0) + 1

    # Sort by frequency descending, take top 3
    sorted_weak = sorted(weak_counts.items(), key=lambda x: -x[1])[:3]

    icons = ["bi-droplet", "bi-calculator", "bi-globe2"]
    topics = []
    for i, (name, count) in enumerate(sorted_weak):
        # Simulate a score: more wrong = lower score
        score = max(20, 80 - count * 15)
        topics.append(
            {
                "name": name,
                "score": score,
                "icon": icons[i] if i < len(icons) else "bi-exclamation-triangle",
            }
        )

    if not topics:
        # Fallback if no weak areas found
        return [
            {"name": "No data yet", "score": 0, "icon": "bi-question-circle"},
        ]
    return topics


def _recent_activity() -> list[dict]:
    """Combine recent uploads and quiz results into an activity feed."""
    activity = []

    # Recent uploads
    uploads = (
        Upload.query.filter_by(user_id=current_user.id)
        .order_by(Upload.upload_date.desc())
        .limit(5)
        .all()
    )
    for u in uploads:
        time_str = _time_ago(u.upload_date)
        activity.append(
            {
                "title": "Notes uploaded",
                "detail": u.file_name,
                "time": time_str,
                "icon": "bi-cloud-upload",
                "type": "upload",
            }
        )

    # Recent quiz results
    results = (
        QuizResult.query.filter_by(user_id=current_user.id)
        .order_by(QuizResult.attempted_at.desc())
        .limit(5)
        .all()
    )
    for r in results:
        time_str = _time_ago(r.attempted_at)
        activity.append(
            {
                "title": f"Quiz completed — {r.topic}",
                "detail": f"Score: {r.percentage}% · {r.total_questions} questions",
                "time": time_str,
                "icon": "bi-journal-check",
                "type": "quiz",
            }
        )

    # Sort by time descending and limit to 8 items
    activity.sort(key=lambda x: x.get("_sort", 0), reverse=True)

    # Add a rough sort key based on time string parsing
    now = datetime.now()
    for item in activity:
        t = item.get("time", "")
        if "minute" in t:
            item["_sort"] = (now - timedelta(minutes=int(t.split()[0]))).timestamp()
        elif "hour" in t:
            item["_sort"] = (now - timedelta(hours=int(t.split()[0]))).timestamp()
        elif "yesterday" in t.lower():
            item["_sort"] = (now - timedelta(days=1)).timestamp()
        elif "day" in t:
            item["_sort"] = (now - timedelta(days=int(t.split()[0]))).timestamp()
        else:
            item["_sort"] = now.timestamp()

    activity.sort(key=lambda x: x["_sort"], reverse=True)
    for item in activity:
        del item["_sort"]

    return activity[:8]


def _time_ago(dt: datetime) -> str:
    """Human-readable 'time ago' string."""
    now = datetime.now()
    diff = now - dt
    if diff.days > 7:
        return dt.strftime("%b %d")
    if diff.days > 1:
        return f"{diff.days} days ago"
    if diff.days == 1:
        return "Yesterday"
    if diff.seconds >= 3600:
        return f"{diff.seconds // 3600} hours ago"
    if diff.seconds >= 60:
        return f"{diff.seconds // 60} minutes ago"
    return "Just now"


def _study_progress() -> int:
    """Calculate study progress percentage based on uploads and quizzes."""
    uploads = _upload_count()
    results = QuizResult.query.filter_by(user_id=current_user.id).count()
    # Assume a "full" study profile is 10 uploads + 15 quizzes
    max_uploads = 10
    max_quizzes = 15
    upload_progress = min(uploads / max_uploads, 1.0) * 50
    quiz_progress = min(results / max_quizzes, 1.0) * 50
    return int(upload_progress + quiz_progress)


@dashboard_bp.route("/dashboard")
@login_required
def index():
    """Main dashboard with real data from database."""
    stats = _quiz_stats()
    topics = _weak_topics()
    activity = _recent_activity()

    hour = datetime.now().hour
    if hour < 12:
        greeting = "Good morning"
    elif hour < 17:
        greeting = "Good afternoon"
    else:
        greeting = "Good evening"

    return render_template(
        "dashboard.html",
        page_title="Dashboard",
        greeting=greeting,
        stats=stats,
        weak_topics=topics,
        recent_activity=activity,
        study_progress=_study_progress(),
        chart_labels=_last_7_days(),
        max_size_mb=current_app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024),
    )