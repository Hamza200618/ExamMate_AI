"""
ExamMate AI — Machine Learning Dashboard Route

Provides an interface to view the trained model's performance,
and analyse topic importance **from the user's uploaded notes only**.

Users select an upload, then click on extracted topic sentences
to see their importance level. Free-form text input is validated
against the uploaded notes to reject off-topic entries.
"""

import json
import os
import re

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
from models.upload import Upload

ml_bp = Blueprint("ml", __name__, url_prefix="/ml")


def _extract_topic_sentences(text: str) -> list[dict]:
    """
    Parse uploaded notes and preserve ALL content while detecting structure.

    Each line is classified as one of:
        - heading   → ALL CAPS, Title Case, numbered (e.g. "1. Topic"), or ends with ":"
        - bullet    → starts with -, *, • or numbered lowercase item
        - sentence  → regular paragraph text (the main content)

    Returns ALL lines (no truncation), up to 120 items.
    """
    lines = text.split("\n")
    topics = []
    current_heading = ""

    # Patterns
    heading_allcaps = re.compile(r"^[A-Z][A-Z\s\-]{4,}$")          # ALL CAPS (5+ chars)
    heading_titlecase = re.compile(r"^[A-Z][a-z]+\s+[A-Z]")        # Title Case starts with 2 cap words
    numbered_heading = re.compile(r"^\d+[\.\)]+\s+[A-Z]")           # "1. Topic" or "1) Topic"
    bullet_line = re.compile(r"^[\s]*[\-\*\•\u2022]\s+")           # -, *, • bullet
    numbered_item = re.compile(r"^\s*\d+[\.\)]\s+[a-z]")            # "1. item" (lowercase start = sub-item)

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue

        # 1) Detect HEADINGS
        # Characteristics: short, no ending punctuation, title-like
        is_heading = False
        word_count = len(stripped.split())
        ends_with_dot = stripped.rstrip().endswith(".")
        ends_with_q = stripped.rstrip().endswith("?")

        if (
            word_count <= 15
            and len(stripped) >= 3
            and not ends_with_dot
            and not ends_with_q
        ):
            if heading_allcaps.match(stripped):
                is_heading = True
            elif heading_titlecase.match(stripped) and word_count >= 2:
                is_heading = True
            elif numbered_heading.match(stripped):
                is_heading = True
            elif stripped.endswith(":") and word_count <= 10:
                is_heading = True

        if is_heading:
            current_heading = stripped.rstrip(":")
            topics.append({
                "index": len(topics),
                "type": "heading",
                "text": stripped,
                "is_heading": True,
            })
            continue

        # 2) Detect BULLET POINTS
        if bullet_line.match(stripped):
            bullet_text = bullet_line.sub("", stripped).strip()
            topics.append({
                "index": len(topics),
                "type": "bullet",
                "text": bullet_text or stripped,
                "heading": current_heading,
                "is_heading": False,
            })
            continue

        # 3) Detect numbered list items (lowercase = continuation, not a heading)
        if numbered_item.match(stripped):
            item_text = re.sub(r"^\s*\d+[\.\)]\s+", "", stripped).strip()
            topics.append({
                "index": len(topics),
                "type": "bullet",
                "text": item_text,
                "heading": current_heading,
                "is_heading": False,
            })
            continue

        # 4) Regular SENTENCE / paragraph line — keep everything
        # Remove leading manual numbering
        clean = re.sub(r"^\s*\d+[\.\)]\s+", "", stripped).strip()
        topics.append({
            "index": len(topics),
            "type": "sentence",
            "text": clean,
            "heading": current_heading,
            "is_heading": False,
        })

    # If text had no newlines at all, split into sentences
    if len(lines) <= 1 and len(text) > 50:
        return _fallback_sentence_split(text)

    # Limit to 120 items for performance (PDFs can be huge)
    return topics[:120]


def _fallback_sentence_split(text: str) -> list[dict]:
    """Fallback for single-line text: split by sentence boundaries."""
    topics = []
    # Try to split by period, question mark, exclamation
    raw = re.split(r"(?<=[.!?])\s+", text)
    for i, s in enumerate(raw):
        s = s.strip()
        if len(s) >= 15:
            topics.append({
                "index": len(topics),
                "type": "sentence",
                "text": s,
                "heading": "",
                "is_heading": False,
            })
    return topics[:80]


@ml_bp.route("/")
@login_required
def index():
    """
    ML Dashboard — shows model metrics and user's uploaded notes
    with extractable topic sentences.
    """
    # Try to load model metrics
    from ml.predict import get_metrics

    metrics = get_metrics()

    # Get all uploads for this user that have text
    all_uploads = (
        Upload.query.filter(
            Upload.user_id == current_user.id,
            Upload.extracted_text.isnot(None),
            Upload.extracted_text != "",
        )
        .order_by(Upload.upload_date.desc())
        .all()
    )

    # Pre-extract topic sentences for each upload (for initial display)
    uploads_with_topics = []
    for up in all_uploads:
        source = up.cleaned_text or up.extracted_text or ""
        sentences = _extract_topic_sentences(source)
        if sentences:
            uploads_with_topics.append({
                "id": up.id,
                "file_name": up.file_name,
                "upload_date": up.upload_date.strftime("%b %d, %Y"),
                "text_length": up.text_length,
                "total_sentences": len(sentences),
                "sample_sentence": sentences[0]["text"][:100] + "…" if len(sentences[0]["text"]) > 100 else sentences[0]["text"],
            })

    return render_template(
        "ml_dashboard.html",
        page_title="ML Analytics",
        metrics=metrics,
        uploads=uploads_with_topics,
    )


@ml_bp.route("/upload/<int:upload_id>")
@login_required
def upload_detail(upload_id):
    """Get topic sentences for a specific upload (AJAX page load)."""
    upload = Upload.query.filter_by(
        id=upload_id, user_id=current_user.id
    ).first_or_404()

    source_text = upload.cleaned_text or upload.extracted_text
    if not source_text:
        flash("No text available for this upload.", "warning")
        return redirect(url_for("ml.index"))

    sentences = _extract_topic_sentences(source_text)

    return render_template(
        "ml_upload_topics.html",
        page_title="Topic Analysis",
        upload=upload,
        sentences=sentences,
    )


@ml_bp.route("/predict", methods=["POST"])
@login_required
def predict():
    """
    AJAX endpoint — predict importance of a topic sentence.
    The sentence MUST come from a verified upload belonging to the user.

    Expects JSON: { "text": "...", "upload_id": int }
    """
    data = request.get_json(silent=True)
    if not data or not data.get("text", "").strip():
        return jsonify({"error": "Missing text to analyse."}), 400

    text = data["text"].strip()
    upload_id = data.get("upload_id")

    if not upload_id:
        return jsonify({"error": "Missing upload_id. Select an upload first."}), 400

    # Verify the upload belongs to the user
    upload = Upload.query.filter_by(
        id=upload_id, user_id=current_user.id
    ).first_or_404()

    # Verify the text actually comes from this upload
    source_text = (upload.cleaned_text or upload.extracted_text or "").lower()
    if text.lower() not in source_text:
        return jsonify({
            "error": (
                "This text does not match any content in your uploaded notes. "
                "Please click on a topic sentence from your upload below."
            )
        }), 400

    try:
        from ml.predict import predict_importance

        result = predict_importance(text)
        return jsonify(result)
    except FileNotFoundError:
        return jsonify({
            "error": "ML model not found. Run `python ml/train.py` first.",
            "needs_training": True,
        }), 503
    except Exception as exc:
        current_app.logger.exception("ML prediction failed")
        return jsonify({"error": f"Prediction error: {exc}"}), 500


@ml_bp.route("/batch-analyse/<int:upload_id>", methods=["POST"])
@login_required
def batch_analyse(upload_id):
    """
    AJAX endpoint — predict importance for ALL topic sentences
    from a specific upload at once.
    Only predicts on sentence-type items (not headings/bullets).
    """
    upload = Upload.query.filter_by(
        id=upload_id, user_id=current_user.id
    ).first_or_404()

    source_text = upload.cleaned_text or upload.extracted_text
    if not source_text:
        return jsonify({"error": "No text available for this upload."}), 400

    all_items = _extract_topic_sentences(source_text)
    # Only predict on sentence-type items (not headings or bullets)
    sentences = [s for s in all_items if not s.get("is_heading") and s.get("type") == "sentence"]
    if not sentences:
        return jsonify({"error": "No sentence-type topics found to analyse."}), 400

    texts = [s["text"] for s in sentences]

    try:
        from ml.predict import predict_batch

        results = predict_batch(texts)
        return jsonify({
            "total": len(results),
            "results": results,
            "summary": _summarise_predictions(results),
            "upload_name": upload.file_name,
        })
    except FileNotFoundError:
        return jsonify({
            "error": "ML model not found. Run `python ml/train.py` first.",
            "needs_training": True,
        }), 503
    except Exception as exc:
        current_app.logger.exception("Batch ML prediction failed")
        return jsonify({"error": f"Batch prediction error: {exc}"}), 500


def _summarise_predictions(results: list[dict]) -> dict:
    """Count how many texts fall into each importance class."""
    counts = {"High": 0, "Medium": 0, "Low": 0}
    for r in results:
        imp = r.get("importance", "Low")
        counts[imp] = counts.get(imp, 0) + 1
    return counts


@ml_bp.route("/train", methods=["POST"])
@login_required
def train():
    """
    AJAX endpoint — trigger model training.
    """
    try:
        import subprocess
        import sys

        result = subprocess.run(
            [sys.executable, "ml/train.py"],
            capture_output=True, text=True, timeout=120,
        )
        if result.returncode != 0:
            return jsonify({
                "error": f"Training failed:\n{result.stderr[:500]}"
            }), 500

        from ml.predict import get_metrics
        metrics = get_metrics()
        return jsonify(metrics)
    except subprocess.TimeoutExpired:
        return jsonify({"error": "Training timed out after 120 seconds."}), 500
    except Exception as exc:
        current_app.logger.exception("ML training failed")
        return jsonify({"error": f"Training error: {exc}"}), 500


@ml_bp.route("/metrics")
@login_required
def metrics():
    """Return evaluation metrics as JSON (for dashboard charts)."""
    from ml.predict import get_metrics

    m = get_metrics()
    if not m:
        return jsonify({"error": "No metrics found. Train the model first.", "needs_training": True}), 404
    return jsonify(m)


# ── Past Paper Pattern Prediction ────────────────────────────────
@ml_bp.route("/predict-pattern/<int:upload_id>", methods=["POST"])
@login_required
def predict_pattern_route(upload_id):
    """
    AJAX endpoint — predict topic pattern distribution for an upload.

    Returns JSON with category probabilities and dominant topic.
    """
    upload = Upload.query.filter_by(
        id=upload_id, user_id=current_user.id
    ).first_or_404()

    source_text = upload.cleaned_text or upload.extracted_text
    if not source_text:
        return jsonify({"error": "No text available for this upload."}), 400

    from ml.predict_pattern import predict_pattern

    result = predict_pattern(source_text)
    return jsonify(result)


@ml_bp.route("/mistake-analysis")
@login_required
def mistake_analysis():
    """
    AJAX endpoint — analyse mistake patterns across all quiz results.

    Returns JSON with category breakdown, per-quiz details, and advice.
    """
    from models.quiz import QuizResult
    from utils.mistake_classifier import batch_classify

    all_results = (
        QuizResult.query.filter_by(user_id=current_user.id)
        .order_by(QuizResult.attempted_at.desc())
        .all()
    )

    result = batch_classify(all_results)
    return jsonify(result)


@ml_bp.route("/mistake-analysis/<int:result_id>")
@login_required
def mistake_analysis_single(result_id):
    """
    AJAX endpoint — analyse mistakes for a single quiz result.
    """
    from models.quiz import QuizResult
    from utils.mistake_classifier import classify_quiz_mistakes

    result = QuizResult.query.filter_by(
        id=result_id, user_id=current_user.id
    ).first_or_404()

    if not result.answers:
        return jsonify({"error": "No answer data for this quiz."}), 400

    classified = classify_quiz_mistakes(result.answers)
    return jsonify(classified)
