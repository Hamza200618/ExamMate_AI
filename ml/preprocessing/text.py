"""
ExamMate AI — Text Preprocessing for ML Pipelines
====================================================

Reusable text cleaning and normalization utilities shared by all ML models.

Supports two backends:
    1. Pure Python (no external deps) — default, uses regex + built-in stopwords
    2. NLTK — for models requiring lemmatization

Usage:
    from ml.preprocessing import preprocess_pipeline, clean_text, chunk_tokens
"""

import re
import unicodedata
from typing import Optional

# ── Built-in stopwords (no external downloads) ─────────────────────
_STOPWORDS: frozenset[str] = frozenset({
    "a", "an", "the", "and", "or", "but", "if", "because", "as", "until",
    "while", "of", "at", "by", "for", "with", "about", "against", "between",
    "into", "through", "during", "before", "after", "above", "below", "to",
    "from", "up", "down", "in", "out", "on", "off", "over", "under", "again",
    "further", "then", "once", "here", "there", "when", "where", "why", "how",
    "all", "each", "every", "both", "few", "more", "most", "other", "some",
    "such", "no", "nor", "not", "only", "own", "same", "so", "than", "too",
    "very", "just", "also", "now", "even", "still", "already", "yet",
    "be", "been", "being", "have", "has", "had", "having", "do", "does",
    "did", "doing", "would", "could", "should", "might", "must", "shall",
    "will", "can", "may", "need", "dare", "ought", "used",
    "i", "me", "my", "myself", "we", "our", "ours", "ourselves",
    "you", "your", "yours", "yourself", "yourselves",
    "he", "him", "his", "himself", "she", "her", "hers", "herself",
    "it", "its", "itself", "they", "them", "their", "theirs", "themselves",
    "what", "which", "who", "whom", "this", "that", "these", "those",
    "am", "is", "are", "was", "were",
})

# Tokens to preserve even if they match stopwords
_KEEP_TOKENS = frozenset({"i.e", "e.g", "vs", "etc", "dr", "mr", "mrs", "ms"})

# Regex patterns
_CLEAN_PATTERN = re.compile(r"[^\w\s'\-\.]")
_WHITESPACE_PATTERN = re.compile(r"\s+")
_TOKEN_PATTERN = re.compile(r"[A-Za-z0-9'\-]+(?:\.[A-Za-z0-9'\-]+)*|[A-Za-z0-9'\-]+")


# ── Step-by-step preprocessing functions ──────────────────────────

def normalize_unicode(text: str) -> str:
    """Normalize unicode (NFKD) and drop non-ASCII characters."""
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")


def remove_symbols(text: str) -> str:
    """Remove punctuation/special chars except letters, digits, spaces, apostrophes, hyphens, periods."""
    return _CLEAN_PATTERN.sub(" ", text)


def collapse_whitespace(text: str) -> str:
    """Replace all whitespace runs with a single space, then strip."""
    return _WHITESPACE_PATTERN.sub(" ", text).strip()


def to_lowercase(text: str) -> str:
    """Convert text to lowercase."""
    return text.lower()


def tokenize_text(text: str) -> list[str]:
    """Split text into word tokens. Handles contractions (don't), hyphenated, dotted terms."""
    return _TOKEN_PATTERN.findall(text)


def remove_stopwords(tokens: list[str]) -> list[str]:
    """Remove stopwords while preserving keep-list tokens."""
    return [t for t in tokens if t not in _STOPWORDS or t in _KEEP_TOKENS]


def filter_short(tokens: list[str], min_length: int = 2) -> list[str]:
    """Remove tokens shorter than *min_length*."""
    return [t for t in tokens if len(t) >= min_length]


# ── Full pipeline ─────────────────────────────────────────────────

def clean_text(
    text: str,
    remove_stop: bool = True,
    min_token_length: int = 2,
    use_nltk: bool = False,
) -> str:
    """
    Clean and normalize text for ML ingestion.

    Parameters
    ----------
    text : str
        Raw input text.
    remove_stop : bool
        Whether to filter stopwords.
    min_token_length : int
        Minimum token length to keep.
    use_nltk : bool
        If True, use NLTK tokenization/lemmatization (requires NLTK installed).

    Returns
    -------
    str
        Cleaned text string.
    """
    if not text or not text.strip():
        return ""

    # 1. Unicode normalization
    text = normalize_unicode(text)

    # 2. Remove unwanted symbols
    text = remove_symbols(text)

    # 3. Collapse whitespace
    text = collapse_whitespace(text)

    # 4. Lowercase
    text = to_lowercase(text)

    if use_nltk:
        return _nltk_pipeline(text, remove_stop, min_token_length)

    # 5. Tokenize (regex)
    tokens = tokenize_text(text)

    # 6. Remove stopwords
    if remove_stop:
        tokens = remove_stopwords(tokens)

    # 7. Filter short tokens
    tokens = filter_short(tokens, min_token_length)

    return " ".join(tokens)


def _nltk_pipeline(text: str, remove_stop: bool, min_length: int) -> str:
    """NLTK-based preprocessing with lemmatization."""
    try:
        import nltk
        from nltk.corpus import stopwords
        from nltk.stem import WordNetLemmatizer
        from nltk.tokenize import word_tokenize
    except ImportError:
        raise ImportError("NLTK is required for use_nltk=True. Install with: pip install nltk")

    # Ensure NLTK data is available
    _ensure_nltk_resources()

    tokens = word_tokenize(text)

    if remove_stop:
        stop_words = set(stopwords.words("english"))
        tokens = [t for t in tokens if t not in stop_words]

    lemmatizer = WordNetLemmatizer()
    tokens = [lemmatizer.lemmatize(t) for t in tokens]

    return " ".join(filter_short(tokens, min_length))


def _ensure_nltk_resources() -> None:
    """Download NLTK resources if missing."""
    import nltk
    resources = ["punkt_tab", "stopwords", "wordnet", "punkt"]
    for resource in resources:
        try:
            nltk.data.find(resource)
        except LookupError:
            try:
                nltk.download(resource, quiet=True)
            except LookupError:
                pass  # fallback — some resources may not be needed


# ── Chunking ──────────────────────────────────────────────────────

def chunk_tokens(
    tokens: list[str],
    chunk_size: int = 200,
    overlap: int = 20,
) -> list[str]:
    """
    Split a token list into overlapping segments.

    Parameters
    ----------
    tokens : list[str]
        List of word tokens.
    chunk_size : int
        Tokens per chunk.
    overlap : int
        Overlapping tokens between chunks.

    Returns
    -------
    list[str]
        List of chunk strings.
    """
    if not tokens:
        return []
    if len(tokens) <= chunk_size:
        return [" ".join(tokens)]

    chunks: list[str] = []
    start = 0
    while start < len(tokens):
        end = min(start + chunk_size, len(tokens))
        chunks.append(" ".join(tokens[start:end]))
        if end == len(tokens):
            break
        start += chunk_size - overlap
    return chunks


def preprocess_pipeline(
    text: str,
    remove_stop: bool = True,
    min_token_length: int = 2,
    use_nltk: bool = False,
    chunk: bool = False,
    chunk_size: int = 200,
    chunk_overlap: int = 20,
) -> str | list[str]:
    """
    Full preprocessing pipeline: clean → optionally chunk.

    Parameters
    ----------
    text : str
        Raw input text.
    remove_stop : bool
        Filter stopwords.
    min_token_length : int
        Minimum token length.
    use_nltk : bool
        Use NLTK lemmatization.
    chunk : bool
        If True, return list of chunks instead of single string.
    chunk_size : int
        Tokens per chunk.
    chunk_overlap : int
        Overlap between chunks.

    Returns
    -------
    str | list[str]
        Cleaned text string, or list of chunk strings if ``chunk=True``.
    """
    cleaned = clean_text(
        text=text,
        remove_stop=remove_stop,
        min_token_length=min_token_length,
        use_nltk=use_nltk,
    )

    if not chunk:
        return cleaned

    tokens = cleaned.split()
    return chunk_tokens(tokens, chunk_size=chunk_size, overlap=chunk_overlap)