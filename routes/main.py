from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from models import db

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    return render_template("index.html", page_title="Home")


@main_bp.route("/health")
def health():
    """Simple health check for local development and deployment."""
    return {"status": "ok", "app": "ExamMate AI"}, 200


@main_bp.route("/language/<lang>")
@login_required
def set_language(lang):
    """Switch the current user's preferred language."""
    allowed = {"English", "Urdu", "Roman Urdu"}
    if lang not in allowed:
        flash("Unsupported language.", "warning")
        return redirect(request.referrer or url_for("main.index"))

    current_user.preferred_language = lang
    db.session.commit()
    flash(f"Language switched to {lang}.", "success")
    return redirect(request.referrer or url_for("main.index"))
