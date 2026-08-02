"""
ExamMate AI — OCR Service

Provides intelligent document processing that handles both digital
and scanned PDFs, as well as image uploads (PNG, JPG, JPEG).

Pipeline:
  1. Detect document type (digital PDF vs scanned PDF vs image)
  2. For digital PDFs: extract text via PyPDF2 (existing)
  3. For scanned PDFs: convert pages to images → OCR → merge text
  4. For images: run OCR directly
  5. Cache OCR results to avoid reprocessing
  6. Return cleaned text to the existing pipeline

Reuses:
  - utils/file_handler.py for file validation
  - utils/text_preprocessing.py for text cleaning
"""

import hashlib
import io
import os
import tempfile
from pathlib import Path
from typing import Optional

from PIL import Image

# Try importing optional OCR dependencies
try:
    import cv2
    import numpy as np
    import pytesseract
    import fitz  # pymupdf for PDF rendering (no poppler needed)
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False

from utils.text_preprocessing import preprocess_text


# ── Configuration ────────────────────────────────────────────────

# OCR cache directory
CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "cache", "ocr")
os.makedirs(CACHE_DIR, exist_ok=True)

# Tesseract path (Windows default)
_TESSERACT_PATHS = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
]

# Set tesseract path if found
for _path in _TESSERACT_PATHS:
    if os.path.exists(_path):
        pytesseract.pytesseract.tesseract_cmd = _path
        break


# ── Document Type Detection ─────────────────────────────────────

def detect_document_type(filepath: str, extension: str) -> str:
    """
    Detect whether a PDF is digital (has selectable text) or scanned (image-based).

    Parameters
    ----------
    filepath : str
        Path to the uploaded file.
    extension : str
        File extension (lowercase, without dot).

    Returns
    -------
    str
        "digital_pdf", "scanned_pdf", "image", or "unknown".
    """
    if extension in ("png", "jpg", "jpeg"):
        return "image"

    if extension != "pdf":
        return "unknown"

    # Try to extract text to determine if digital
    try:
        from PyPDF2 import PdfReader
        reader = PdfReader(filepath)
        total_text = ""
        for page in reader.pages:
            text = page.extract_text() or ""
            total_text += text
            if len(total_text) > 100:
                break

        if len(total_text.strip()) > 50:
            return "digital_pdf"
        else:
            return "scanned_pdf"
    except Exception:
        return "scanned_pdf"


# ── Image Preprocessing (OpenCV) ─────────────────────────────────

def preprocess_image(image: Image.Image) -> Image.Image:
    """
    Enhance image quality for better OCR accuracy.

    Steps:
      1. Convert PIL Image to OpenCV format
      2. Convert to grayscale
      3. Denoise (bilateral filter)
      4. Deskew (rotation correction)
      5. Threshold (binary)
      6. Convert back to PIL Image

    Parameters
    ----------
    image : PIL.Image
        Input image from pdf2image or direct upload.

    Returns
    -------
    PIL.Image
        Preprocessed image ready for OCR.
    """
    try:
        # Convert PIL to OpenCV
        img = np.array(image.convert("RGB"))
        img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)

        # 1. Grayscale
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # 2. Denoise (bilateral filter preserves edges)
        denoised = cv2.bilateralFilter(gray, 9, 75, 75)

        # 3. Deskew (rotation correction)
        coords = np.column_stack(np.where(denoised > 0))
        if len(coords) > 0:
            angle = cv2.minAreaRect(coords)[-1]
            if angle < -45:
                angle = 90 + angle
            elif angle < 45:
                angle = -angle
            else:
                angle = 0

            if abs(angle) > 0.5:
                h, w = denoised.shape[:2]
                center = (w // 2, h // 2)
                matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
                denoised = cv2.warpAffine(
                    denoised, matrix, (w, h),
                    flags=cv2.INTER_CUBIC,
                    borderMode=cv2.BORDER_REPLICATE,
                )

        # 4. Adaptive threshold
        thresholded = cv2.adaptiveThreshold(
            denoised, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY, 11, 2,
        )

        # 5. Convert back to PIL
        return Image.fromarray(thresholded)

    except Exception:
        # If OpenCV fails, return original image
        return image


# ── OCR Execution ───────────────────────────────────────────────

def _get_cache_key(filepath: str) -> str:
    """Generate a cache key based on file content hash."""
    hasher = hashlib.md5()
    with open(filepath, "rb") as f:
        # Read first 1MB for faster hashing
        chunk = f.read(1024 * 1024)
        hasher.update(chunk)
    return hasher.hexdigest()


def _get_cached_text(cache_key: str) -> Optional[str]:
    """Retrieve cached OCR text if available."""
    cache_path = os.path.join(CACHE_DIR, f"{cache_key}.txt")
    if os.path.exists(cache_path):
        with open(cache_path, "r", encoding="utf-8") as f:
            return f.read()
    return None


def _cache_text(cache_key: str, text: str):
    """Cache OCR result to avoid reprocessing."""
    cache_path = os.path.join(CACHE_DIR, f"{cache_key}.txt")
    try:
        with open(cache_path, "w", encoding="utf-8") as f:
            f.write(text)
    except Exception:
        pass  # Silently fail if caching fails


def ocr_image(image: Image.Image, lang: str = "eng") -> str:
    """
    Run OCR on a single image.

    Parameters
    ----------
    image : PIL.Image
        The image to process.
    lang : str
        Tesseract language code (default: "eng").

    Returns
    -------
    str
        Extracted text.
    """
    if not OCR_AVAILABLE:
        return ""

    # Preprocess
    processed = preprocess_image(image)

    # OCR with config for better accuracy
    config = "--oem 3 --psm 6"  # LSTM engine + uniform block of text
    try:
        text = pytesseract.image_to_string(processed, lang=lang, config=config)
        return text.strip()
    except Exception:
        return ""


def ocr_pdf(filepath: str, progress_callback=None) -> str:
    """
    Run OCR on a PDF (every page converted to image using pymupdf).

    Parameters
    ----------
    filepath : str
        Path to the PDF file.
    progress_callback : callable, optional
        Function to call with progress messages.

    Returns
    -------
    str
        Merged text from all pages.
    """
    if not OCR_AVAILABLE:
        return ""

    # Check cache first
    cache_key = _get_cache_key(filepath)
    cached = _get_cached_text(cache_key)
    if cached is not None:
        return cached

    if progress_callback:
        progress_callback("Converting PDF pages to images...")

    all_text = []
    try:
        # Use pymupdf (fitz) — no poppler needed
        doc = fitz.open(filepath)
        total = len(doc)
        for i in range(total):
            if progress_callback:
                pct = int((i + 1) / total * 100)
                progress_callback(f"Running OCR on page {i + 1} of {total}... ({pct}%)")

            page = doc[i]
            # Render page to image at 300 DPI
            mat = fitz.Matrix(300 / 72, 300 / 72)
            pix = page.get_pixmap(matrix=mat)
            img_data = pix.tobytes("png")
            image = Image.open(io.BytesIO(img_data))

            text = ocr_image(image)
            if text:
                all_text.append(text)

        doc.close()
    except Exception as exc:
        return ""

    merged = "\n\n".join(all_text)

    # Cache result
    if merged.strip():
        _cache_text(cache_key, merged)

    return merged


def ocr_file(filepath: str, extension: str, progress_callback=None) -> str:
    """
    Run OCR on any supported file (PDF or image).

    Parameters
    ----------
    filepath : str
        Path to the file.
    extension : str
        File extension (lowercase, without dot).
    progress_callback : callable, optional
        Function to call with progress messages.

    Returns
    -------
    str
        Extracted text from OCR.
    """
    if extension in ("png", "jpg", "jpeg"):
        if not OCR_AVAILABLE:
            return ""
        try:
            image = Image.open(filepath)
            if progress_callback:
                progress_callback("Running OCR on image...")
            return ocr_image(image)
        except Exception:
            return ""

    if extension == "pdf":
        return ocr_pdf(filepath, progress_callback)

    return ""


# ── High-level Processing Pipeline ───────────────────────────────

def process_document(filepath: str, extension: str, progress_callback=None) -> dict:
    """
    Process a document and return extracted text.

    Automatically detects the document type and applies the appropriate
    extraction method (digital PDF extraction vs OCR).

    Parameters
    ----------
    filepath : str
        Path to the uploaded file.
    extension : str
        File extension (lowercase, without dot).
    progress_callback : callable, optional
        Function to receive progress messages.

    Returns
    -------
    dict
        {
            "text": str,
            "method": "digital" | "ocr" | "image_ocr",
            "pages": int,
            "document_type": str,
        }
    """
    doc_type = detect_document_type(filepath, extension)

    result = {
        "text": "",
        "method": "none",
        "pages": 0,
        "document_type": doc_type,
    }

    if doc_type == "digital_pdf":
        if progress_callback:
            progress_callback("Digital PDF detected. Extracting text...")
        from PyPDF2 import PdfReader
        try:
            reader = PdfReader(filepath)
            parts = []
            for page in reader.pages:
                text = page.extract_text() or ""
                parts.append(text)
            result["text"] = "\n\n".join(parts).strip()
            result["method"] = "digital"
            result["pages"] = len(reader.pages)
            if progress_callback:
                progress_callback("Text extracted successfully.")
        except Exception as exc:
            if progress_callback:
                progress_callback(f"Digital extraction failed: {exc}. Trying OCR...")
            # Fall through to OCR
            return _fallback_to_ocr(filepath, extension, result, progress_callback)

    elif doc_type == "scanned_pdf":
        if progress_callback:
            progress_callback("Scanned PDF detected. Running OCR...")
        return _fallback_to_ocr(filepath, extension, result, progress_callback)

    elif doc_type == "image":
        if progress_callback:
            progress_callback("Image detected. Running OCR...")
        if OCR_AVAILABLE:
            text = ocr_file(filepath, extension, progress_callback)
            if text:
                result["text"] = text
                result["method"] = "image_ocr"
                result["pages"] = 1
                if progress_callback:
                    progress_callback("OCR completed.")
            else:
                if progress_callback:
                    progress_callback(
                        "No readable text could be extracted from this document. "
                        "Please upload a clearer scan or higher-quality image."
                    )
        else:
            result["text"] = ""

    # Clean text through existing preprocessing pipeline
    if result["text"]:
        result["text"] = preprocess_text(result["text"])

    return result


def _fallback_to_ocr(filepath: str, extension: str, result: dict, progress_callback) -> dict:
    """Fallback: try OCR if digital extraction failed."""
    if not OCR_AVAILABLE:
        result["text"] = ""
        return result

    text = ocr_file(filepath, extension, progress_callback)
    if text:
        result["text"] = text
        result["method"] = "ocr"
        if progress_callback:
            progress_callback("OCR completed successfully.")
    else:
        if progress_callback:
            progress_callback(
                "No readable text could be extracted from this document. "
                "Please upload a clearer scan or higher-quality PDF."
            )

    return result