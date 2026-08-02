"""
ExamMate AI — Multi-Provider AI Integration

Provides reusable functions to call either Groq or Anthropic Claude API for:
    - Summarising uploaded notes
    - Generating multiple-choice questions (MCQs)
    - Generating important short questions
    - Generating explanations of key concepts

Switching providers only requires changing AI_PROVIDER in .env.
"""

import json
import os
from typing import Optional

import requests
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
_AI_PROVIDER = os.getenv("AI_PROVIDER", "groq").lower().strip()

# Groq settings
_GROQ_API_KEY = os.getenv("go_groq", "")
_GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
_GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

# Anthropic settings
_ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
_ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
_ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5")
_ANTHROPIC_VERSION = "2023-06-01"

_TIMEOUT = 120  # seconds


class AIAPIError(Exception):
    """Raised when the AI API call fails."""


class GroqAPIError(AIAPIError):
    """Raised when the Groq API call fails."""


class AnthropicAPIError(AIAPIError):
    """Raised when the Anthropic API call fails."""


# ---------------------------------------------------------------------------
# Provider-specific implementations
# ---------------------------------------------------------------------------

def _groq_headers() -> dict[str, str]:
    if not _GROQ_API_KEY:
        raise GroqAPIError("go_groq is not set in the environment.")
    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {_GROQ_API_KEY}",
    }


def _groq_payload(prompt: str) -> dict:
    return {
        "model": _GROQ_MODEL,
        "messages": [
            {
                "role": "user",
                "content": prompt,
            }
        ],
        "temperature": 0.7,
        "max_tokens": 4096,
    }


def _call_groq(prompt: str) -> str:
    """
    Send *prompt* to the Groq API and return the response text.

    Raises
    ------
    GroqAPIError
        If the API key is missing, the request fails, or the response
        is malformed.
    """
    try:
        resp = requests.post(
            _GROQ_URL,
            headers=_groq_headers(),
            json=_groq_payload(prompt),
            timeout=_TIMEOUT,
        )
    except requests.RequestException as exc:
        raise GroqAPIError(f"Groq API request failed: {exc}") from exc

    if resp.status_code != 200:
        detail = resp.text[:500] if resp.text else "no details"
        raise GroqAPIError(
            f"Groq API returned HTTP {resp.status_code}: {detail}"
        )

    try:
        data = resp.json()
        choices = data.get("choices", [])
        if not choices:
            raise GroqAPIError("Groq returned no choices.")
        message = choices[0].get("message", {})
        content = message.get("content", "")
        return content.strip()
    except (KeyError, IndexError, ValueError) as exc:
        raise GroqAPIError(f"Failed to parse Groq response: {exc}") from exc


def _anthropic_headers() -> dict[str, str]:
    if not _ANTHROPIC_API_KEY:
        raise AnthropicAPIError("ANTHROPIC_API_KEY is not set in the environment.")
    return {
        "Content-Type": "application/json",
        "x-api-key": _ANTHROPIC_API_KEY,
        "anthropic-version": _ANTHROPIC_VERSION,
    }


def _anthropic_payload(prompt: str) -> dict:
    return {
        "model": _ANTHROPIC_MODEL,
        "max_tokens": 4096,
        "messages": [
            {
                "role": "user",
                "content": prompt,
            }
        ],
    }


def _call_anthropic(prompt: str) -> str:
    """
    Send *prompt* to the Anthropic Claude API and return the response text.

    Raises
    ------
    AnthropicAPIError
        If the API key is missing, the request fails, or the response
        is malformed.
    """
    try:
        resp = requests.post(
            _ANTHROPIC_URL,
            headers=_anthropic_headers(),
            json=_anthropic_payload(prompt),
            timeout=_TIMEOUT,
        )
    except requests.RequestException as exc:
        raise AnthropicAPIError(f"Anthropic API request failed: {exc}") from exc

    if resp.status_code != 200:
        detail = resp.text[:500] if resp.text else "no details"
        raise AnthropicAPIError(
            f"Anthropic API returned HTTP {resp.status_code}: {detail}"
        )

    try:
        data = resp.json()
        content_blocks = data.get("content", [])
        if not content_blocks:
            raise AnthropicAPIError("Anthropic returned no content.")
        texts = []
        for block in content_blocks:
            if block.get("type") == "text":
                texts.append(block.get("text", ""))
        result = "".join(texts).strip()
        if not result:
            raise AnthropicAPIError("Anthropic returned empty content.")
        return result
    except (KeyError, IndexError, ValueError) as exc:
        raise AnthropicAPIError(f"Failed to parse Anthropic response: {exc}") from exc


# ---------------------------------------------------------------------------
# Provider-agnostic dispatcher
# ---------------------------------------------------------------------------

def _call_ai(prompt: str) -> str:
    """
    Send *prompt* to the active AI provider (Groq or Anthropic)
    based on the AI_PROVIDER environment variable.

    Raises
    ------
    AIAPIError (or subclass)
        If the API call fails.
    """
    if _AI_PROVIDER == "anthropic":
        return _call_anthropic(prompt)
    # Default to Groq
    return _call_groq(prompt)


# ---------------------------------------------------------------------------
# Prompt builders & public helpers
# ---------------------------------------------------------------------------

def _build_prompt(task: str, text: str, language: str = "English") -> str:
    """
    Wrap *text* in a generic instruction prompt.

    Parameters
    ----------
    task : str
        Description of what the AI should do (e.g. "summarise").
    text : str
        The cleaned / raw text to analyse.
    language : str
        Target output language.
    """
    return (
        f"You are an expert educational AI assistant for ExamMate.\n"
        f"Answer in {language}.\n\n"
        f"{task}\n\n"
        f"--- Source text ---\n{text.strip()[:15000]}\n"
        f"--- End source text ---"
    )


def generate_summary(text: str, language: str = "English") -> str:
    """Generate a concise summary of the given *text*."""
    prompt = _build_prompt(
        "Write a clear, concise summary of the source text above. "
        "Highlight the key concepts and main points. "
        "Use bullet points for readability.",
        text,
        language,
    )
    return _call_ai(prompt)


def generate_mcqs(
    text: str,
    count: int = 5,
    language: str = "English",
) -> list[dict]:
    """
    Generate *count* multiple-choice questions from *text*.

    Returns a list of dicts::

        [
            {
                "question": "...",
                "options": ["A. ...", "B. ...", "C. ...", "D. ..."],
                "answer": "A",
                "explanation": "..."
            },
            ...
        ]
    """
    prompt = _build_prompt(
        f"Generate exactly {count} multiple-choice questions based on the "
        f"source text above. Each question must have exactly 4 options (A–D) "
        f"and one correct answer.\n\n"
        f"Return ONLY valid JSON — an array of objects with these keys:\n"
        f"  - \"question\": str\n"
        f"  - \"options\": [str, str, str, str]  (prefixed \"A. \", \"B. \", etc.)\n"
        f"  - \"answer\": str (the letter, e.g. \"A\")\n"
        f"  - \"explanation\": str\n\n"
        f"Do NOT include any text outside the JSON array.",
        text,
        language,
    )
    raw = _call_ai(prompt)
    return _parse_json_list(raw, "MCQs")


def generate_short_questions(
    text: str,
    count: int = 5,
    language: str = "English",
) -> list[dict]:
    """
    Generate *count* important short questions from *text*.

    Returns a list of dicts::

        [
            {
                "question": "...",
                "answer": "...",
                "difficulty": "easy|medium|hard"
            },
            ...
        ]
    """
    prompt = _build_prompt(
        f"Generate exactly {count} important short-answer questions based on "
        f"the source text above, suitable for exam preparation.\n\n"
        f"Return ONLY valid JSON — an array of objects with these keys:\n"
        f"  - \"question\": str\n"
        f"  - \"answer\": str (concise model answer)\n"
        f"  - \"difficulty\": \"easy\" | \"medium\" | \"hard\"\n\n"
        f"Do NOT include any text outside the JSON array.",
        text,
        language,
    )
    raw = _call_ai(prompt)
    return _parse_json_list(raw, "short questions")


def generate_explanations(
    text: str,
    topics: Optional[list[str]] = None,
    language: str = "English",
) -> list[dict]:
    """
    Generate explanations for key concepts found in *text*.

    If *topics* is given, explain those specific topics; otherwise the AI
    identifies them automatically.

    Returns a list of dicts::

        [
            {
                "topic": "...",
                "explanation": "...",
                "analogy": "..."
            },
            ...
        ]
    """
    topic_instruction = (
        f"Explain the following topics from the source text: {', '.join(topics)}."
        if topics
        else "Identify and explain 3–5 key concepts from the source text."
    )
    prompt = _build_prompt(
        f"{topic_instruction}\n\n"
        f"For each concept, provide:\n"
        f"  - topic: the concept name\n"
        f"  - explanation: a clear, detailed explanation\n"
        f"  - analogy: a real-world analogy to help understanding\n\n"
        f"Return ONLY valid JSON — an array of objects.\n"
        f"Do NOT include any text outside the JSON array.",
        text,
        language,
    )
    raw = _call_ai(prompt)
    return _parse_json_list(raw, "explanations")


def grade_short_answer(
    student_answer: str,
    reference_answer: str,
    question: str = "",
) -> dict:
    """
    Grade a student's short answer against a reference answer.

    Uses AI to evaluate semantic similarity and returns a score 0–100
    with qualitative feedback.

    Parameters
    ----------
    student_answer : str
        The answer provided by the student.
    reference_answer : str
        The expected / model answer.
    question : str
        The original question (for context).

    Returns
    -------
    dict
        {
            "score": int (0–100),
            "feedback": str,
            "strengths": list[str],
            "weaknesses": list[str],
        }
    """
    prompt = (
        f"You are an expert educational evaluator for ExamMate.\n\n"
        f"Question: {question}\n\n"
        f"Reference answer: {reference_answer}\n\n"
        f"Student answer: {student_answer}\n\n"
        f"Evaluate the student's answer against the reference answer. "
        f"Consider semantic similarity, key concepts covered, and accuracy.\n\n"
        f"Return ONLY valid JSON with these keys:\n"
        f"  - \"score\": int (0–100, where 100 = perfect match)\n"
        f"  - \"feedback\": str (2–3 sentence qualitative assessment)\n"
        f"  - \"strengths\": [str] (list of what the student got right)\n"
        f"  - \"weaknesses\": [str] (list of what was missed or incorrect)\n\n"
        f"Do NOT include any text outside the JSON object."
    )
    raw = _call_ai(prompt)
    return _parse_json_dict(raw, "grade")


def generate_all(
    text: str,
    language: str = "English",
    mcq_count: int = 5,
    question_count: int = 5,
) -> dict:
    """
    Convenience: generate summary + MCQs + short questions + explanations
    in a single call context.  (Still calls the API 4 times, but this
    function handles all the parsing.)

    Returns a dict::

        {
            "summary": "...",
            "mcqs": [...],
            "questions": [...],
            "explanations": [...]
        }
    """
    return {
        "summary": generate_summary(text, language),
        "mcqs": json.dumps(generate_mcqs(text, mcq_count, language)),
        "questions": json.dumps(generate_short_questions(text, question_count, language)),
        "explanations": json.dumps(generate_explanations(text, language)),
    }


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _parse_json_dict(raw: str, label: str) -> dict:
    """
    Attempt to extract a JSON object from *raw* text.

    Strips markdown fences if present, then parses JSON.

    Raises AIAPIError if parsing fails.
    """
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        first_newline = cleaned.find("\n")
        if first_newline != -1:
            cleaned = cleaned[first_newline:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3].rstrip()

    cleaned = cleaned.strip()
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise AIAPIError(
            f"Failed to parse {label} JSON from AI response: {exc}\n"
            f"Raw snippet: {raw[:300]}"
        ) from exc

    if not isinstance(data, dict):
        raise AIAPIError(
            f"Expected a JSON object for {label}, got {type(data).__name__}."
        )
    return data


def _parse_json_list(raw: str, label: str) -> list:
    """
    Attempt to extract a JSON array from *raw* text (models sometimes
    wrap code in markdown fences).

    Raises AIAPIError if parsing fails.
    """
    # Strip optional markdown code fences
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        first_newline = cleaned.find("\n")
        if first_newline != -1:
            cleaned = cleaned[first_newline:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3].rstrip()

    cleaned = cleaned.strip()
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise AIAPIError(
            f"Failed to parse {label} JSON from AI response: {exc}\n"
            f"Raw snippet: {raw[:300]}"
        ) from exc

    if not isinstance(data, list):
        raise AIAPIError(
            f"Expected a JSON array for {label}, got {type(data).__name__}."
        )
    return data