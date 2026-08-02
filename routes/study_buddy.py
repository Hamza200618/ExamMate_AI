"""
ExamMate AI — AI Study Buddy Blueprint

Provides a chat interface where users can ask questions about their
uploaded notes. The system retrieves relevant chunks and answers
using the Groq API, constrained to the user's content only.

Routes:
  /study-buddy              — Main chat page (GET)
  /study-buddy/ask          — AJAX endpoint for asking questions (POST)
  /study-buddy/select       — AJAX endpoint to select an upload (POST)
  /study-buddy/history      — AJAX endpoint to load chat history (GET)
  /study-buddy/save         — AJAX endpoint to save a message (POST)
  /study-buddy/clear        — AJAX endpoint to clear conversation (DELETE)
"""

import json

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
from models.study_buddy import ChatMessage
from models.upload import Upload
from utils.study_buddy import ask_study_buddy, chunk_text

study_buddy_bp = Blueprint("study_buddy", __name__, url_prefix="/study-buddy")


@study_buddy_bp.route("/")
@login_required
def index():
    """Render the AI Study Buddy chat page."""
    uploads = (
        Upload.query.filter(
            Upload.user_id == current_user.id,
            Upload.extracted_text.isnot(None),
            Upload.extracted_text != "",
        )
        .order_by(Upload.upload_date.desc())
        .all()
    )

    upload_list = [
        {
            "id": u.id,
            "file_name": u.file_name,
            "upload_date": u.upload_date.strftime("%b %d, %Y"),
            "text_length": u.text_length,
        }
        for u in uploads
    ]

    return render_template(
        "study_buddy.html",
        page_title="AI Study Buddy",
        uploads=upload_list,
    )


@study_buddy_bp.route("/select", methods=["POST"])
@login_required
def select_upload():
    """
    AJAX endpoint — select an upload and pre-compute chunks.

    Expects JSON: { "upload_id": int }
    Returns JSON with chunk count and preview.
    """
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "Invalid request."}), 400

    upload_id = data.get("upload_id")
    if not upload_id:
        return jsonify({"error": "Missing upload_id."}), 400

    upload = Upload.query.filter_by(
        id=upload_id, user_id=current_user.id
    ).first_or_404()

    source_text = upload.cleaned_text or upload.extracted_text
    if not source_text:
        return jsonify({"error": "No text available in this upload."}), 400

    chunks = chunk_text(source_text)

    return jsonify({
        "success": True,
        "upload_name": upload.file_name,
        "chunk_count": len(chunks),
        "total_chars": len(source_text),
        "chunks": chunks,
    })


@study_buddy_bp.route("/ask", methods=["POST"])
@login_required
def ask():
    """
    AJAX endpoint — ask a question about the selected upload.
    Saves the Q&A pair to the database for persistence.

    Expects JSON: { "question": str, "chunks": [str], "language": str, "upload_id": int, "upload_name": str }
    """
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "Invalid request."}), 400

    question = data.get("question", "").strip()
    chunks = data.get("chunks", [])
    language = data.get("language", "English")
    upload_id = data.get("upload_id")
    upload_name = data.get("upload_name", "")

    if not question:
        return jsonify({"error": "Please enter a question."}), 400

    if not chunks:
        return jsonify({"error": "No notes loaded. Select an upload first."}), 400

    # Save user message
    user_msg = ChatMessage(
        user_id=current_user.id,
        upload_id=upload_id,
        upload_name=upload_name,
        role="user",
        content=question,
    )
    db.session.add(user_msg)

    # Get answer from AI
    result = ask_study_buddy(
        question=question,
        chunks=chunks,
        top_k=3,
        language=language,
    )

    if result["error"]:
        return jsonify({"error": result["error"]}), 500

    # Save buddy message
    buddy_msg = ChatMessage(
        user_id=current_user.id,
        upload_id=upload_id,
        upload_name=upload_name,
        role="buddy",
        content=result["answer"],
        sources=json.dumps(result["sources"]),
    )
    db.session.add(buddy_msg)
    db.session.commit()

    return jsonify({
        "success": True,
        "answer": result["answer"],
        "sources": result["sources"],
        "message_id": buddy_msg.id,
    })


@study_buddy_bp.route("/history")
@login_required
def history():
    """
    AJAX endpoint — load chat history for the current user.

    Returns JSON array of messages, most recent last.
    """
    messages = (
        ChatMessage.query
        .filter_by(user_id=current_user.id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )

    return jsonify([
        {
            "id": m.id,
            "role": m.role,
            "content": m.content,
            "upload_id": m.upload_id,
            "upload_name": m.upload_name,
            "sources": json.loads(m.sources) if m.sources else None,
            "created_at": m.created_at.isoformat(),
        }
        for m in messages
    ])


@study_buddy_bp.route("/clear", methods=["POST"])
@login_required
def clear():
    """
    AJAX endpoint — clear all chat messages for the current user.

    Expects JSON: {} (empty)
    Returns JSON confirmation.
    """
    try:
        ChatMessage.query.filter_by(user_id=current_user.id).delete()
        db.session.commit()
        return jsonify({"success": True, "message": "Conversation cleared."})
    except Exception as exc:
        db.session.rollback()
        current_app.logger.exception("Failed to clear chat history")
        return jsonify({"error": f"Failed to clear: {exc}"}), 500