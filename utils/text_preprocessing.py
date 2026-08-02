"""
ExamMate AI — Text Preprocessing Module

Cleans raw extracted text and prepares it for AI question generation
and ML model training pipelines.

Pipeline order:
    1. decode / normalize unicode
    2. remove unwanted symbols (punctuation, special chars)
    3. collapse whitespace
    4. lowercase
    5. tokenize (NLTK)
    6. remove stopwords (NLTK)
    7. optional: chunk into fixed-size segments
"""

import re
import unicodedata
from typing import Optional

# ---------------------------------------------------------------------------
# English stopword list (built-in — no external downloads needed)
# ---------------------------------------------------------------------------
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
    "am", "is", "are", "was", "were", "being",
    "has", "have", "had",
    "do", "does", "did", "doing",
    "would", "could", "should", "might", "must",
    "shall", "will", "can", "may",
    "need", "dare", "ought", "used",
    "here", "there", "when", "where", "why", "how",
    "a", "an", "the",
    "and", "but", "if", "or", "because", "as", "until", "while",
    "of", "at", "by", "for", "with", "about", "against", "between",
    "into", "through", "during", "before", "after", "above", "below", "to",
    "from", "up", "down", "in", "out", "on", "off", "over", "under",
    "again", "further", "then", "once",
})

# Common abbreviations to preserve even if they match a stopword
_KEEP_TOKENS = frozenset({"i.e", "e.g", "vs", "etc", "dr", "mr", "mrs", "ms"})

# Keep only word characters, spaces, apostrophes, hyphens, and periods
_CLEAN_PATTERN = re.compile(r"[^\w\s'\-\.]")

# Collapse multiple spaces / newlines / tabs into a single space
_WHITESPACE_PATTERN = re.compile(r"\s+")

# Tokenization regex — splits on whitespace and common punctuation boundaries
_TOKEN_PATTERN = re.compile(r"[A-Za-z0-9'\-]+(?:\.[A-Za-z0-9'\-]+)*|[A-Za-z0-9'\-]+")


# ---------------------------------------------------------------------------
# Step 1 — Normalize unicode characters (NFKD decomposition)
# ---------------------------------------------------------------------------
def normalize_text(text: str) -> str:
    """Normalize unicode characters (NFKD) to separate accents and drop them."""
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")


# ---------------------------------------------------------------------------
# Step 2 — Remove unwanted symbols / punctuation
# ---------------------------------------------------------------------------
def remove_unwanted_symbols(text: str) -> str:
    """
    Remove punctuation and special characters except:
        - letters / digits / underscores
        - spaces
        - apostrophes (')
        - hyphens (-)
        - periods (.)
    """
    return _CLEAN_PATTERN.sub(" ", text)


# ---------------------------------------------------------------------------
# Step 3 — Collapse whitespace
# ---------------------------------------------------------------------------
def collapse_whitespace(text: str) -> str:
    """Replace all runs of whitespace with a single space, then strip."""
    return _WHITESPACE_PATTERN.sub(" ", text).strip()


# ---------------------------------------------------------------------------
# Step 4 — Lowercase
# ---------------------------------------------------------------------------
def to_lowercase(text: str) -> str:
    """Convert text to lowercase."""
    return text.lower()


# ---------------------------------------------------------------------------
# Step 5 — Tokenize (regex-based — no external dependencies)
# ---------------------------------------------------------------------------
def tokenize_text(text: str) -> list[str]:
    """
    Split *text* into word tokens using a regex pattern.

    Handles hyphenated words, contractions (don't, it's), abbreviated
    forms (i.e., e.g.), and dotted terms (U.S.A).
    """
    return _TOKEN_PATTERN.findall(text)


# ---------------------------------------------------------------------------
# Step 6 — Remove stopwords (built-in list — no external downloads)
# ---------------------------------------------------------------------------
def remove_stopwords(tokens: list[str], language: str = "english") -> list[str]:
    """
    Remove stopwords from *tokens*.

    Preserves tokens that are in _KEEP_TOKENS (e.g. "i.e", "etc").
    The *language* parameter is accepted for interface compatibility but
    only English stopwords are currently supported.
    """
    return [t for t in tokens if t not in _STOPWORDS or t in _KEEP_TOKENS]


# ---------------------------------------------------------------------------
# Full pipeline
# ---------------------------------------------------------------------------
def preprocess_text(
    text: str,
    language: str = "english",
    remove_stop: bool = True,
    min_token_length: int = 2,
) -> str:
    """
    Run the full preprocessing pipeline on *text* and return a cleaned string.

    Steps
    -----
    1. Normalize unicode
    2. Remove unwanted symbols
    3. Collapse whitespace & strip
    4. Lowercase
    5. Tokenize (NLTK)
    6. Remove stopwords (optional)
    7. Filter tokens shorter than *min_token_length*
    8. Re-join into a single string

    Parameters
    ----------
    text : str
        Raw extracted text (e.g. from PyPDF2).
    language : str
        NLTK stopwords language identifier (default ``"english"``).
    remove_stop : bool
        Whether to remove stopwords (default ``True``).
    min_token_length : int
        Minimum character length for a token to be kept (default ``2``).

    Returns
    -------
    str
        Cleaned, tokenized, optionally stopword-filtered text.
    """
    if not text or not text.strip():
        return ""

    # 1 – unicode normalisation
    text = normalize_text(text)

    # 2 – remove symbols
    text = remove_unwanted_symbols(text)

    # 3 – collapse whitespace
    text = collapse_whitespace(text)

    # 4 – lowercase
    text = to_lowercase(text)

    # 5 – tokenize
    tokens = tokenize_text(text)

    # 6 – remove stopwords
    if remove_stop:
        tokens = remove_stopwords(tokens, language)

    # 7 – filter short tokens
    tokens = [t for t in tokens if len(t) >= min_token_length]

    # 8 – re-join
    return " ".join(tokens)


# ---------------------------------------------------------------------------
# Chunking helper — split tokens into fixed-size segments for AI / ML
# ---------------------------------------------------------------------------
def chunk_tokens(
    tokens: list[str],
    chunk_size: int = 200,
    overlap: int = 20,
) -> list[str]:
    """
    Split a token list into overlapping segments of *chunk_size* tokens.

    Useful for feeding chunks to Gemini / LLM when the source text is long.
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


# ---------------------------------------------------------------------------
# Convenience: preprocess + chunk in one call
# ---------------------------------------------------------------------------
def preprocess_and_chunk(
    text: str,
    language: str = "english",
    remove_stop: bool = True,
    min_token_length: int = 2,
    chunk_size: int = 200,
    chunk_overlap: int = 20,
) -> list[str]:
    """
    Preprocess *text* and then split into overlapping chunks.
    Returns a list of cleaned text segments ready for AI/ML ingestion.
    """
    cleaned = preprocess_text(
        text=text,
        language=language,
        remove_stop=remove_stop,
        min_token_length=min_token_length,
    )
    tokens = cleaned.split()
    return chunk_tokens(tokens, chunk_size=chunk_size, overlap=chunk_overlap)