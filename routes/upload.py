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
from models.upload import Upload
from utils.file_handler import UploadError, process_upload
from utils.text_preprocessing import preprocess_text

upload_bp = Blueprint("upload", __name__)


@upload_bp.route("/upload", methods=["GET", "POST"])
@login_required
def index():
    preview_upload = None
    preview_id = request.args.get("preview_id", type=int)

    if preview_id:
        preview_upload = Upload.query.filter_by(
            id=preview_id, user_id=current_user.id
        ).first()
        if not preview_upload:
            flash("Upload not found.", "error")

    recent_uploads = (
        Upload.query.filter_by(user_id=current_user.id)
        .order_by(Upload.upload_date.desc())
        .limit(10)
        .all()
    )

    if request.method == "POST":
        file = request.files.get("file")
        try:
            # process_upload now returns 4 values (includes ocr_info dict)
            original_name, extracted_text, _filepath, ocr_info = process_upload(
                file,
                current_app.config["UPLOAD_FOLDER"],
                current_user.id,
                current_app.config["MAX_CONTENT_LENGTH"],
            )

            cleaned = preprocess_text(extracted_text) if extracted_text else None

            record = Upload(
                user_id=current_user.id,
                file_name=original_name,
                extracted_text=extracted_text or None,
                cleaned_text=cleaned,
            )
            db.session.add(record)
            db.session.commit()

            if not extracted_text:
                flash(
                    f'"{original_name}" uploaded, but no text could be extracted. '
                    "Please upload a clearer scan or higher-quality PDF.",
                    "warning",
                )
            else:
                method = ocr_info.get("method", "digital")
                if method == "ocr":
                    flash(
                        f'"{original_name}" uploaded and processed via OCR.',
                        "success",
                    )
                elif method == "image_ocr":
                    flash(
                        f'"{original_name}" uploaded and text extracted from image.',
                        "success",
                    )
                else:
                    flash(
                        f'"{original_name}" uploaded and processed successfully.',
                        "success",
                    )

            return redirect(url_for("upload.index", preview_id=record.id))

        except UploadError as exc:
            flash(str(exc), "error")
        except Exception as exc:
            db.session.rollback()
            current_app.logger.exception("Upload failed")
            flash(f"Upload error: {exc}", "error")

        return redirect(url_for("upload.index"))

    return render_template(
        "upload.html",
        page_title="Upload Notes",
        recent_uploads=recent_uploads,
        preview_upload=preview_upload,
        max_size_mb=current_app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024),
    )
