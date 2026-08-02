import os
import uuid

from PyPDF2 import PdfReader
from werkzeug.utils import secure_filename

# Import OCR service for fallback on scanned PDFs / images
from utils.ocr_service import process_document, OCR_AVAILABLE


class UploadError(Exception):
    """Raised when file upload or processing fails."""

    pass


# Extended allowed extensions — now includes images
ALLOWED_EXTENSIONS = {"pdf", "txt", "png", "jpg", "jpeg"}


def allowed_extension(filename: str, allowed: set[str] = None) -> bool:
    if not filename or "." not in filename:
        return False
    if allowed is None:
        allowed = ALLOWED_EXTENSIONS
    return filename.rsplit(".", 1)[1].lower() in allowed


def validate_file_signature(file_stream, extension: str) -> bool:
    """Basic content validation beyond extension checking."""
    pos = file_stream.tell()
    header = file_stream.read(8)
    file_stream.seek(pos)

    if extension == "pdf":
        return header.startswith(b"%PDF")
    if extension == "txt":
        return True
    if extension in ("png", "jpg", "jpeg"):
        # PNG: 89 50 4E 47, JPEG: FF D8 FF, JPG: FF D8 FF
        if extension == "png":
            return header[:4] == b"\x89PNG"
        return header[:2] == b"\xff\xd8"
    return True


def extract_text_from_pdf(file_stream) -> tuple[str, str]:
    """
    Extract text from a PDF. Returns (text, method).
    method is "digital" if text was extracted, "scanned" if OCR needed.
    """
    try:
        reader = PdfReader(file_stream)
        parts = []
        for page in reader.pages:
            text = page.extract_text()
            if text:
                parts.append(text)
        combined = "\n\n".join(parts).strip()
        if combined:
            return combined, "digital"
        # No text found — save file first, then do OCR
        return "", "needs_ocr"
    except Exception as exc:
        raise UploadError(f"Failed to read PDF: {exc}") from exc


def extract_text_from_txt(file_stream) -> str:
    raw = file_stream.read()
    if not raw:
        return ""
    for encoding in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            return raw.decode(encoding).strip()
        except UnicodeDecodeError:
            continue
    raise UploadError("Could not decode text file.")


def extract_text(file_stream, extension: str) -> tuple[str, str]:
    """
    Extract text from a file.
    Returns (text, method) where method is "digital", "needs_ocr", or "image".
    """
    file_stream.seek(0)
    if extension == "pdf":
        text, method = extract_text_from_pdf(file_stream)
        return text, method
    if extension == "txt":
        return extract_text_from_txt(file_stream), "digital"
    if extension in ("png", "jpg", "jpeg"):
        # Images: return empty — OCR will handle after saving
        return "", "image"
    raise UploadError("Unsupported file type.")


def build_stored_filename(original_filename: str) -> str:
    safe = secure_filename(original_filename)
    if not safe:
        safe = "upload"
    unique = uuid.uuid4().hex[:12]
    return f"{unique}_{safe}"


def ensure_user_upload_dir(base_folder: str, user_id: int) -> str:
    user_dir = os.path.join(base_folder, str(user_id))
    os.makedirs(user_dir, exist_ok=True)
    return user_dir


def save_upload_file(file_storage, base_folder: str, user_id: int, original_filename: str) -> str:
    """Save file securely under uploads/{user_id}/. Returns absolute path."""
    extension = original_filename.rsplit(".", 1)[1].lower()
    if not allowed_extension(original_filename, ALLOWED_EXTENSIONS):
        raise UploadError("Only PDF, TXT, PNG, and JPG files are allowed.")

    file_storage.seek(0)
    if not validate_file_signature(file_storage.stream, extension):
        raise UploadError("File content does not match the expected type.")

    user_dir = ensure_user_upload_dir(base_folder, user_id)
    stored_name = build_stored_filename(original_filename)
    filepath = os.path.join(user_dir, stored_name)

    file_storage.seek(0)
    file_storage.save(filepath)

    return filepath


def process_upload(
    file_storage,
    base_folder: str,
    user_id: int,
    max_size: int,
    progress_callback=None,
) -> tuple[str, str, str, dict]:
    """
    Validate, extract text (with OCR fallback), and save file.

    Parameters
    ----------
    file_storage : FileStorage
        The uploaded file.
    base_folder : str
        Base upload directory.
    user_id : int
        User ID for directory structure.
    max_size : int
        Maximum file size in bytes.
    progress_callback : callable, optional
        Function to call with progress messages.

    Returns
    -------
    tuple[str, str, str, dict]
        (original_filename, extracted_text, stored_filepath, ocr_info)
        ocr_info contains: {"method": str, "document_type": str, "pages": int}
    """
    if not file_storage or not file_storage.filename:
        raise UploadError("No file selected.")

    original = file_storage.filename.strip()
    if not allowed_extension(original, ALLOWED_EXTENSIONS):
        raise UploadError(
            "Invalid file type. Only PDF, TXT, PNG, and JPG files are allowed."
        )

    file_storage.stream.seek(0, os.SEEK_END)
    size = file_storage.stream.tell()
    file_storage.stream.seek(0)
    if size > max_size:
        raise UploadError(
            f"File too large. Maximum size is {max_size // (1024 * 1024)} MB."
        )

    if size == 0:
        raise UploadError("The uploaded file is empty.")

    extension = original.rsplit(".", 1)[1].lower()
    file_storage.stream.seek(0)

    if not validate_file_signature(file_storage.stream, extension):
        raise UploadError("File content does not match the expected type.")

    # Save file first (needed for OCR processing)
    file_storage.seek(0)
    filepath = save_upload_file(file_storage, base_folder, user_id, original)

    # Extract text — with OCR fallback for scanned PDFs / images
    extracted = ""
    ocr_info = {"method": "none", "document_type": "unknown", "pages": 0}

    if extension == "txt":
        # TXT files: direct read
        with open(filepath, "rb") as f:
            extracted = extract_text_from_txt(f)
        ocr_info["method"] = "digital"
        ocr_info["document_type"] = "text"
    elif extension == "pdf":
        # PDF: try digital extraction first
        with open(filepath, "rb") as f:
            try:
                text, method = extract_text_from_pdf(f)
                if method == "digital":
                    extracted = text
                    ocr_info["method"] = "digital"
                    ocr_info["document_type"] = "digital_pdf"
                else:
                    # No digital text — use OCR
                    if progress_callback:
                        progress_callback("No digital text found. Running OCR...")
                    ocr_result = process_document(filepath, extension, progress_callback)
                    extracted = ocr_result.get("text", "")
                    ocr_info = ocr_result
            except Exception as exc:
                # Fallback to OCR
                if progress_callback:
                    progress_callback("Digital extraction failed. Trying OCR...")
                ocr_result = process_document(filepath, extension, progress_callback)
                extracted = ocr_result.get("text", "")
                ocr_info = ocr_result
    elif extension in ("png", "jpg", "jpeg"):
        # Images: run OCR directly
        if progress_callback:
            progress_callback("Image detected. Running OCR...")
        ocr_result = process_document(filepath, extension, progress_callback)
        extracted = ocr_result.get("text", "")
        ocr_info = ocr_result

    return original, extracted, filepath, ocr_info
