"""
ExamMate AI — Text Feature Extraction
=======================================

Reusable text-to-feature converters for ML models.

Provides:
    - TF-IDF vectorization (sklearn)
    - Basic statistical features (word count, sentence count, readability)
    - Keyword density scoring
"""

from typing import Optional

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from ml.config.settings import TFIDF_DEFAULTS


class TextFeatureExtractor:
    """
    Extract numerical features from educational text.

    Supports TF-IDF vectorization and basic text statistics
    that can be used as inputs to any ML model.

    Usage:
        extractor = TextFeatureExtractor()
        tfidf_matrix = extractor.fit_transform(corpus)
        stats = extractor.extract_statistics(text)
    """

    def __init__(self, max_features: int = None, ngram_range: tuple = None):
        """
        Parameters
        ----------
        max_features : int, optional
            Maximum TF-IDF features (default from settings).
        ngram_range : tuple, optional
            N-gram range (default from settings).
        """
        self._vectorizer: Optional[TfidfVectorizer] = None
        self._is_fitted = False
        self._config = {
            "max_features": max_features or TFIDF_DEFAULTS["max_features"],
            "ngram_range": ngram_range or TFIDF_DEFAULTS["ngram_range"],
        }

    # ── TF-IDF ────────────────────────────────────────────────────

    def fit(self, texts: list[str]) -> "TextFeatureExtractor":
        """Fit the TF-IDF vectorizer on a corpus."""
        self._vectorizer = TfidfVectorizer(
            max_features=self._config["max_features"],
            ngram_range=self._config["ngram_range"],
            min_df=2,
            max_df=0.85,
        )
        self._vectorizer.fit(texts)
        self._is_fitted = True
        return self

    def transform(self, texts: list[str]) -> np.ndarray:
        """Transform texts into TF-IDF feature matrix."""
        if not self._is_fitted or self._vectorizer is None:
            raise RuntimeError("TextFeatureExtractor not fitted. Call .fit() first.")
        return self._vectorizer.transform(texts).toarray()

    def fit_transform(self, texts: list[str]) -> np.ndarray:
        """Fit and transform in one step."""
        self.fit(texts)
        return self.transform(texts)

    @property
    def feature_count(self) -> int:
        """Number of TF-IDF features."""
        if self._vectorizer is None:
            return 0
        return len(self._vectorizer.get_feature_names_out())

    @property
    def feature_names(self) -> list[str]:
        """Get feature names from fitted vectorizer."""
        if self._vectorizer is None:
            return []
        return self._vectorizer.get_feature_names_out().tolist()

    def get_vectorizer(self) -> Optional[TfidfVectorizer]:
        """Return the fitted TfidfVectorizer (for serialization)."""
        return self._vectorizer

    def set_vectorizer(self, vectorizer: TfidfVectorizer) -> None:
        """Set a pre-fitted vectorizer (for deserialization)."""
        self._vectorizer = vectorizer
        self._is_fitted = True

    # ── Basic text statistics ─────────────────────────────────────

    @staticmethod
    def extract_statistics(text: str) -> dict:
        """
        Compute basic text statistics.

        Returns
        -------
        dict with keys: word_count, sentence_count, avg_word_length, char_count
        """
        if not text or not text.strip():
            return {
                "word_count": 0,
                "sentence_count": 0,
                "avg_word_length": 0.0,
                "char_count": 0,
            }

        words = text.split()
        # Simple sentence splitting
        import re
        sentences = re.split(r"[.!?]+", text)
        sentences = [s.strip() for s in sentences if s.strip()]

        return {
            "word_count": len(words),
            "sentence_count": len(sentences),
            "avg_word_length": round(sum(len(w) for w in words) / len(words), 2) if words else 0.0,
            "char_count": len(text),
        }

    @staticmethod
    def keyword_density(text: str, keywords: list[str]) -> dict:
        """
        Compute keyword density for a list of keywords.

        Parameters
        ----------
        text : str
            Text to analyse.
        keywords : list[str]
            Keywords to look for.

        Returns
        -------
        dict mapping keyword -> density (0.0 to 1.0)
        """
        if not text or not keywords:
            return {}

        text_lower = text.lower()
        words = text_lower.split()
        total_words = len(words)

        if total_words == 0:
            return {kw: 0.0 for kw in keywords}

        densities = {}
        for kw in keywords:
            kw_lower = kw.lower()
            count = text_lower.count(kw_lower)
            densities[kw] = round(count / total_words, 4)

        return densities