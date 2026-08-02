"""
ExamMate AI — Smart Exam Predictor Blueprint

Provides a dedicated dashboard for:
  - Uploading lecture notes + past papers (≤10 each)
  - AI-powered topic categorization
  - TF-IDF / cosine similarity analysis
  - Guess Paper generation with probability scores
  - Interactive charts + PDF download

Routes:
  /exam-predictor          — Main dashboard (GET)
  /exam-predictor/upload   — Upload files (POST)
  /exam-predictor/analyse  — Trigger analysis (POST)
"""

import io
import json
import os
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
    send_file,
)
from flask_login import current_user, login_required

from models import db
from models.guess_paper import GuessPaperResult
from models.upload import Upload
from utils.file_handler import UploadError, process_upload
from utils.exam_predictor import analyze_papers, extract_texts_from_files
from utils.pdf_generator import generate_guess_paper_pdf

exam_predictor_bp = Blueprint("exam_predictor", __name__, url_prefix="/exam-predictor")

# Maximum number of files per category
MAX_FILES = 10


# ── Guess Paper persistence helpers ─────────────────────────────
def _save_guess_paper_result(user_id, lecture_ids, past_paper_ids, report):
    """Save or update the Guess Paper result for this user."""
    existing = GuessPaperResult.query.filter_by(user_id=user_id).first()
    if existing:
        db.session.delete(existing)
        db.session.flush()

    result = GuessPaperResult(
        user_id=user_id,
        lecture_ids=json.dumps(lecture_ids),
        past_paper_ids=json.dumps(past_paper_ids),
        report_data=json.dumps(report),
        lecture_course=report.get("lecture_course", ""),
        paper_course=report.get("paper_course", ""),
        detected_course=report.get("detected_course", ""),
        confidence=report.get("confidence_score", {}).get("overall", 0),
    )
    db.session.add(result)
    db.session.commit()


@exam_predictor_bp.route("/saved-result")
@login_required
def saved_result():
    """
    AJAX endpoint — load the last saved Guess Paper result for this user.

    Returns JSON with the saved report, file IDs, and metadata.
    Returns 404 if no saved result exists.
    """
    result = (
        GuessPaperResult.query
        .filter_by(user_id=current_user.id)
        .order_by(GuessPaperResult.created_at.desc())
        .first()
    )

    if not result:
        return jsonify({"exists": False}), 404

    return jsonify({
        "exists": True,
        "id": result.id,
        "lecture_ids": json.loads(result.lecture_ids) if result.lecture_ids else [],
        "past_paper_ids": json.loads(result.past_paper_ids) if result.past_paper_ids else [],
        "report_data": json.loads(result.report_data) if result.report_data else {},
        "lecture_course": result.lecture_course,
        "paper_course": result.paper_course,
        "detected_course": result.detected_course,
        "confidence": result.confidence,
        "created_at": result.created_at.isoformat(),
    })


@exam_predictor_bp.route("/clear-result", methods=["POST"])
@login_required
def clear_result():
    """
    AJAX endpoint — delete the saved Guess Paper result for this user.

    Returns JSON confirmation.
    """
    try:
        GuessPaperResult.query.filter_by(user_id=current_user.id).delete()
        db.session.commit()
        return jsonify({"success": True, "message": "Prediction data cleared."})
    except Exception as exc:
        db.session.rollback()
        current_app.logger.exception("Failed to clear guess paper result")
        return jsonify({"error": f"Failed to clear: {exc}"}), 500


@exam_predictor_bp.route("/")
@login_required
def index():
    """Render the AI Guess Paper Generator dashboard."""
    return render_template(
        "exam_predictor.html",
        page_title="AI Guess Paper Generator",
        max_files=MAX_FILES,
    )


@exam_predictor_bp.route("/upload", methods=["POST"])
@login_required
def upload_file():
    """
    AJAX endpoint — upload a lecture note or past paper.

    Expects multipart form: { file: File, category: "lecture" | "past_paper" }
    Returns JSON with upload status.
    """
    file = request.files.get("file")
    category = request.form.get("category", "lecture")

    if not file:
        return jsonify({"error": "No file provided."}), 400

    if category not in ("lecture", "past_paper"):
        return jsonify({"error": "Invalid category."}), 400

    try:
        # process_upload now returns 4 values
        original_name, extracted_text, filepath, ocr_info = process_upload(
            file,
            current_app.config["UPLOAD_FOLDER"],
            current_user.id,
            current_app.config["MAX_CONTENT_LENGTH"],
        )

        # Store in DB
        record = Upload(
            user_id=current_user.id,
            file_name=original_name,
            extracted_text=extracted_text or None,
        )
        db.session.add(record)
        db.session.commit()

        method = ocr_info.get("method", "digital")

        if not extracted_text:
            return jsonify({
                "success": True,
                "id": record.id,
                "file_name": original_name,
                "category": category,
                "warning": "File uploaded but no text could be extracted. Please upload a clearer scan or higher-quality PDF.",
                "text_length": 0,
                "ocr_method": method,
                "document_type": ocr_info.get("document_type", "unknown"),
            })

        return jsonify({
            "success": True,
            "id": record.id,
            "file_name": original_name,
            "category": category,
            "text_length": len(extracted_text),
            "ocr_method": method,
            "document_type": ocr_info.get("document_type", "unknown"),
        })

    except UploadError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        current_app.logger.exception("Exam predictor upload failed")
        return jsonify({"error": f"Upload failed: {exc}"}), 500


@exam_predictor_bp.route("/analyse", methods=["POST"])
@login_required
def analyse():
    """
    AJAX endpoint — analyse uploaded files and generate Guess Paper.

    Expects JSON: { "lecture_ids": [int], "past_paper_ids": [int] }
    Returns JSON with full Guess Paper report.
    """
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "Invalid request."}), 400

    lecture_ids = data.get("lecture_ids", [])
    past_paper_ids = data.get("past_paper_ids", [])

    if not lecture_ids and not past_paper_ids:
        return jsonify({"error": "No files selected for analysis."}), 400

    if not past_paper_ids:
        return jsonify({"error": "At least one past paper is required."}), 400

    # Fetch lecture records
    lecture_records = []
    if lecture_ids:
        lecture_records = (
            Upload.query.filter(
                Upload.id.in_(lecture_ids),
                Upload.user_id == current_user.id,
            ).all()
        )

    # Fetch past paper records
    past_paper_records = (
        Upload.query.filter(
            Upload.id.in_(past_paper_ids),
            Upload.user_id == current_user.id,
        ).all()
    )

    if not past_paper_records:
        return jsonify({"error": "Past papers not found."}), 404

    # Extract texts
    lecture_texts = extract_texts_from_files(lecture_records)
    past_paper_texts = extract_texts_from_files(past_paper_records)

    if not past_paper_texts:
        return jsonify({"error": "No text could be extracted from the past papers."}), 400

    # Run analysis
    try:
        report = analyze_papers(lecture_texts, past_paper_texts)

        # Save result to database for persistence
        _save_guess_paper_result(
            user_id=current_user.id,
            lecture_ids=lecture_ids,
            past_paper_ids=past_paper_ids,
            report=report,
        )

        return jsonify(report)
    except Exception as exc:
        current_app.logger.exception("Exam prediction analysis failed")
        return jsonify({"error": f"Analysis failed: {exc}"}), 500


@exam_predictor_bp.route("/download-pdf", methods=["POST"])
@login_required
def download_pdf():
    """
    AJAX endpoint — generate and download the Guess Paper as a PDF.

    Expects JSON: same as /analyse endpoint
    Returns PDF file download.
    """
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "Invalid request."}), 400

    lecture_ids = data.get("lecture_ids", [])
    past_paper_ids = data.get("past_paper_ids", [])

    if not past_paper_ids:
        return jsonify({"error": "At least one past paper is required."}), 400

    # Fetch records
    lecture_records = []
    if lecture_ids:
        lecture_records = (
            Upload.query.filter(
                Upload.id.in_(lecture_ids),
                Upload.user_id == current_user.id,
            ).all()
        )

    past_paper_records = (
        Upload.query.filter(
            Upload.id.in_(past_paper_ids),
            Upload.user_id == current_user.id,
        ).all()
    )

    if not past_paper_records:
        return jsonify({"error": "Past papers not found."}), 404

    lecture_texts = extract_texts_from_files(lecture_records)
    past_paper_texts = extract_texts_from_files(past_paper_records)

    if not past_paper_texts:
        return jsonify({"error": "No text could be extracted from past papers."}), 400

    try:
        report = analyze_papers(lecture_texts, past_paper_texts)

        if report.get("course_valid") is False:
            return jsonify({"error": report.get("error", "Course mismatch.")}), 400

        pdf_bytes = generate_guess_paper_pdf(report)

        course_name = report.get("detected_course", "Guess Paper")
        date_str = datetime.now().strftime("%Y%m%d")
        filename = f"{course_name}_Guess_Paper_{date_str}.pdf"
        filename = filename.replace(" ", "_")

        return send_file(
            io.BytesIO(pdf_bytes),
            mimetype="application/pdf",
            as_attachment=True,
            download_name=filename,
        )

    except Exception as exc:
        current_app.logger.exception("PDF generation failed")
        return jsonify({"error": f"PDF generation failed: {exc}"}), 500
