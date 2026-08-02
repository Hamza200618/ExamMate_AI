"""
ExamMate AI — Translation Service

Provides English ↔ Urdu and Roman Urdu translation using deep-translator.
Also provides a simple label mapping for Jinja2 templates to render
dynamic UI text based on the user's preferred language.
"""

from deep_translator import GoogleTranslator


# ---------------------------------------------------------------------------
# Supported languages
# ---------------------------------------------------------------------------
SUPPORTED_LANGUAGES = {
    "English": "en",
    "Urdu": "ur",
    "Roman Urdu": "ur",  # Same source language; handled via transliteration fallback
}

# Language codes for GoogleTranslator
LANG_CODE_MAP = {
    "English": "en",
    "Urdu": "ur",
}


def get_language_code(language_name: str) -> str:
    """Map user-friendly language name to Google Translate code."""
    return LANG_CODE_MAP.get(language_name, "en")


# ---------------------------------------------------------------------------
# Translation helpers
# ---------------------------------------------------------------------------

def translate_text(text: str, target_language: str = "Urdu") -> str:
    """
    Translate *text* to *target_language* using GoogleTranslator.

    Parameters
    ----------
    text : str
        The text to translate.
    target_language : str
        Target language name (``"Urdu"`` or ``"English"``).

    Returns
    -------
    str
        Translated text, or original text if translation fails.
    """
    if not text or not text.strip():
        return text or ""

    target_code = LANG_CODE_MAP.get(target_language, "en")
    if target_code == "en" and target_language != "English":
        target_code = "ur"  # default to Urdu

    try:
        translator = GoogleTranslator(source="auto", target=target_code)
        result = translator.translate(text.strip()[:5000])
        return result.strip() if result else text
    except Exception:
        return text


def translate_ui_label(label: str, language: str) -> str:
    """
    Translate a UI label into the user's preferred language.

    If the language is English, returns the label unchanged.
    For Urdu, translates via GoogleTranslate.
    For Roman Urdu, returns a lookup from a built-in dictionary.
    """
    if language == "English":
        return label
    if language == "Urdu":
        return translate_text(label, "Urdu")
    if language == "Roman Urdu":
        return _roman_urdu_lookup(label, label)
    return label


# ---------------------------------------------------------------------------
# Roman Urdu label dictionary (common UI strings)
# ---------------------------------------------------------------------------
_ROMAN_URDU_LABELS: dict[str, str] = {
    "Home": "Ghar",
    "Dashboard": "Dashboard",
    "Upload": "Upload",
    "Quizzes": "Test",
    "Analytics": "Analytics",
    "Languages": "Zubanein",
    "Profile": "Profile",
    "Sign In": "Sign In",
    "Sign Up": "Sign Up",
    "Logout": "Logout",
    "Settings": "Settings",
    "Save Changes": "Tabdeeli Mehfooz Karein",
    "Cancel": "Mansookh Karein",
    "Create Account": "Account Banayein",
    "Welcome back": "Khush Amdeed",
    "Password": "Password",
    "Email": "Email",
    "Username": "Username",
    "Search": "Talash Karein",
    "Delete": "Delete Karein",
    "Edit": "Tarmeem Karein",
    "View": "Dekhein",
    "Back": "Wapas",
    "Next": "Agay",
    "Submit": "Submit Karein",
    "Upload Notes": "Notes Upload Karein",
    "AI Content": "AI Material",
    "Generate": "Tayyar Karein",
    "Summary": "Khulasa",
    "Questions": "Sawalat",
    "Explanations": "Wazahat",
    "Study Notes": "Study Notes",
    "Recent Uploads": "Haleen Uploads",
    "File": "File",
    "Date": "Tareekh",
    "Action": "Amal",
    "Size": "Hajam",
    "Preview": "Jhalak Dekhein",
    "Show Answer": "Jawab Dikhayein",
    "Show full text": "Mukammal Text Dikhayein",
    "Collapse": "Band Karein",
    "All Content": "Tamam Material",
    "Summary Only": "Sirf Khulasa",
    "MCQs Only": "Sirf MCQ",
    "Short Questions Only": "Sirf Chotay Sawalat",
    "Explanations Only": "Sirf Wazahat",
    "Regenerate": "Dobara Tayyar Karein",
    "History": "Tareekh",
    "Ready to Generate": "Tayyar Hai",
    "Generating AI Content": "AI Material Tayyar Ho Raha Hai",
}


def _roman_urdu_lookup(label: str, fallback: str = "") -> str:
    """Return the Roman Urdu translation of *label*, or *fallback* if unknown."""
    return _ROMAN_URDU_LABELS.get(label, fallback or label)


# ---------------------------------------------------------------------------
# Convenience: translate generated AI content fields
# ---------------------------------------------------------------------------

def translate_ai_content(
    summary: str | None,
    mcqs_json: str | None,
    questions_json: str | None,
    explanations_json: str | None,
    target_language: str,
) -> tuple:
    """
    Translate all AI-generated content fields to *target_language*.

    Returns ``(summary, mcqs_json, questions_json, explanations_json)``
    with the translated content.
    """
    import json

    if target_language == "English":
        return summary, mcqs_json, questions_json, explanations_json

    # Translate summary
    translated_summary = (
        translate_text(summary, target_language) if summary else None
    )

    # Translate MCQs
    translated_mcqs = None
    if mcqs_json:
        try:
            mcqs = json.loads(mcqs_json)
            for mcq in mcqs:
                mcq["question"] = translate_text(mcq.get("question", ""), target_language)
                mcq["options"] = [
                    translate_text(opt, target_language) for opt in mcq.get("options", [])
                ]
                mcq["explanation"] = translate_text(
                    mcq.get("explanation", ""), target_language
                )
            translated_mcqs = json.dumps(mcqs)
        except (json.JSONDecodeError, Exception):
            translated_mcqs = mcqs_json

    # Translate short questions
    translated_questions = None
    if questions_json:
        try:
            questions = json.loads(questions_json)
            for q in questions:
                q["question"] = translate_text(q.get("question", ""), target_language)
                q["answer"] = translate_text(q.get("answer", ""), target_language)
            translated_questions = json.dumps(questions)
        except (json.JSONDecodeError, Exception):
            translated_questions = questions_json

    # Translate explanations
    translated_explanations = None
    if explanations_json:
        try:
            explanations = json.loads(explanations_json)
            for e in explanations:
                e["topic"] = translate_text(e.get("topic", ""), target_language)
                e["explanation"] = translate_text(
                    e.get("explanation", ""), target_language
                )
                e["analogy"] = (
                    translate_text(e.get("analogy", ""), target_language)
                    if e.get("analogy")
                    else ""
                )
            translated_explanations = json.dumps(explanations)
        except (json.JSONDecodeError, Exception):
            translated_explanations = explanations_json

    return (
        translated_summary,
        translated_mcqs,
        translated_questions,
        translated_explanations,
    )