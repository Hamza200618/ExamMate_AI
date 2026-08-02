import json

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required

from models import db
from models.generated import GeneratedContent
from models.upload import Upload
from utils.gemini_ai import (
    AIAPIError,
    generate_explanations,
    generate_mcqs,
    generate_short_questions,
    generate_summary,
)
from utils.translator import translate_ai_content

gemini_bp = Blueprint("gemini", __name__, url_prefix="/ai")


@gemini_bp.route("/generate/<int:upload_id>", methods=["GET", "POST"])
@login_required
def generate(upload_id):
    """Generate AI content for a specific upload."""
    upload = Upload.query.filter_by(
        id=upload_id, user_id=current_user.id
    ).first_or_404()

    # Use cleaned text if available, otherwise fall back to raw
    source_text = upload.cleaned_text or upload.extracted_text
    if not source_text:
        flash("No text available for this upload.", "warning")
        return redirect(url_for("upload.index", preview_id=upload.id))

    if request.method == "POST":
        action = request.form.get("action", "all")
        language = request.form.get("language", "English")

        try:
            if action == "summary":
                summary = generate_summary(source_text, language)
                mcqs = questions = explanations = None
            elif action == "mcqs":
                summary = None
                mcqs = json.dumps(generate_mcqs(source_text, language=language))
                questions = explanations = None
            elif action == "questions":
                summary = mcqs = explanations = None
                questions = json.dumps(
                    generate_short_questions(source_text, language=language)
                )
            elif action == "explanations":
                summary = mcqs = questions = None
                explanations = json.dumps(
                    generate_explanations(source_text, language=language)
                )
            else:  # "all"
                summary = generate_summary(source_text, language)
                mcqs = json.dumps(generate_mcqs(source_text, language=language))
                questions = json.dumps(
                    generate_short_questions(source_text, language=language)
                )
                explanations = json.dumps(
                    generate_explanations(source_text, language=language)
                )

            content = GeneratedContent(
                user_id=current_user.id,
                upload_id=upload.id,
                summary=summary,
                mcqs=mcqs,
                questions=questions,
                explanations=explanations,
                language=language,
            )
            db.session.add(content)
            db.session.commit()

            flash("AI content generated successfully!", "success")
            return redirect(
                url_for("gemini.view", upload_id=upload.id, content_id=content.id)
            )

        except AIAPIError as exc:
            flash(str(exc), "error")
            current_app.logger.warning("AI API generation failed: %s", exc)
        except Exception:
            db.session.rollback()
            current_app.logger.exception("AI generation failed")
            flash(
                "An unexpected error occurred while generating content. "
                "Please try again.",
                "error",
            )

        return redirect(url_for("upload.index", preview_id=upload.id))

    # GET — show the generation page with the upload context
    existing = (
        GeneratedContent.query.filter_by(
            user_id=current_user.id, upload_id=upload.id
        )
        .order_by(GeneratedContent.created_at.desc())
        .first()
    )

    return render_template(
        "generated_content.html",
        page_title="AI Content Generation",
        upload=upload,
        existing=existing,
    )


@gemini_bp.route("/view/<int:upload_id>/<int:content_id>")
@login_required
def view(upload_id, content_id):
    """View previously generated AI content."""
    upload = Upload.query.filter_by(
        id=upload_id, user_id=current_user.id
    ).first_or_404()

    content = GeneratedContent.query.filter_by(
        id=content_id, user_id=current_user.id, upload_id=upload.id
    ).first_or_404()

    return render_template(
        "generated_content.html",
        page_title="AI Generated Content",
        upload=upload,
        content=content,
    )


@gemini_bp.route("/history/<int:upload_id>")
@login_required
def history(upload_id):
    """Show all generated content for a specific upload."""
    upload = Upload.query.filter_by(
        id=upload_id, user_id=current_user.id
    ).first_or_404()

    all_content = (
        GeneratedContent.query.filter_by(
            user_id=current_user.id, upload_id=upload.id
        )
        .order_by(GeneratedContent.created_at.desc())
        .all()
    )

    return render_template(
        "generated_content.html",
        page_title="Generation History",
        upload=upload,
        content_list=all_content,
    )