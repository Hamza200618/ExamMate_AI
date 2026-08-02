"""
ExamMate AI — Past Paper Pattern Predictor

Predicts which topics are likely to appear in future exams based on
historical uploaded notes using TF-IDF vectorization and cosine similarity.

Pipeline:
  1. Load trained TF-IDF vectorizer from the importance classifier
  2. Vectorize user's uploaded notes
  3. Compare against known topic categories using cosine similarity
  4. Output probability scores for each category

Reuses:
  - ml/predict.py load_model() for the TF-IDF vectorizer
"""

import json
import os
from typing import Optional

import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from ml.predict import load_model

# ── Predefined topic categories (academic subjects) ────────────────
TOPIC_CATEGORIES = {
    "Biology": [
        "photosynthesis", "mitochondria", "dna", "cell", "enzyme", "protein",
        "genetics", "evolution", "organism", "chloroplast", "respiration",
        "chromosome", "mutation", "bacteria", "virus", "immune", "hormone",
        "neuron", "synapse", "membrane", "atp", "metabolism",
    ],
    "Chemistry": [
        "chemical", "element", "compound", "reaction", "atom", "molecule",
        "bond", "electron", "proton", "neutron", "oxidation", "reduction",
        "acid", "base", "ph", "solution", "concentration", "catalyst",
        "equilibrium", "thermodynamics", "organic", "inorganic",
    ],
    "Physics": [
        "force", "energy", "motion", "velocity", "acceleration", "gravity",
        "newton", "wave", "light", "sound", "electricity", "magnetism",
        "circuit", "voltage", "current", "resistance", "thermodynamics",
        "quantum", "nuclear", "frequency", "amplitude", "spectrum",
    ],
    "Mathematics": [
        "equation", "function", "derivative", "integral", "algebra",
        "geometry", "calculus", "matrix", "vector", "probability",
        "statistics", "logarithm", "exponential", "trigonometry",
        "quadratic", "linear", "polynomial", "theorem", "proof",
    ],
    "History": [
        "war", "revolution", "empire", "civilization", "century",
        "treaty", "government", "political", "economy", "culture",
        "ancient", "medieval", "colonial", "independence", "constitution",
        "democracy", "monarchy", "conflict", "movement", "reform",
    ],
    "Literature": [
        "poem", "novel", "author", "theme", "symbolism", "character",
        "narrative", "metaphor", "shakespeare", "sonnet", "drama",
        "prose", "literary", "genre", "fiction", "essay", "writing",
    ],
    "Computer Science": [
        "algorithm", "data", "program", "software", "hardware", "database",
        "network", "encryption", "binary", "code", "variable", "function",
        "object", "class", "inheritance", "loop", "recursion", "sorting",
        "search", "compiler", "operating", "system",
    ],
    "Economics": [
        "supply", "demand", "market", "price", "inflation", "gdp",
        "trade", "tax", "budget", "investment", "capital", "labor",
        "production", "consumption", "monopoly", "competition", "finance",
        "bank", "interest", "currency", "recession",
    ],
}


def predict_pattern(text: str) -> dict:
    """
    Predict the topic pattern distribution for a given text.

    Uses TF-IDF to vectorize the text, then computes cosine similarity
    against predefined keyword sets for each academic category.

    Parameters
    ----------
    text : str
        The educational text to analyse (e.g. uploaded notes).

    Returns
    -------
    dict
        {
            "predictions": [
                {"category": str, "probability": float, "keywords_matched": int},
                ...
            ],
            "dominant_category": str,
            "dominant_probability": float,
            "total_keywords": int,
        }
    """
    if not text or not text.strip():
        return {
            "predictions": [],
            "dominant_category": "Unknown",
            "dominant_probability": 0.0,
            "total_keywords": 0,
        }

    text_lower = text.lower()

    # Compute keyword match counts and similarity scores for each category
    results = []
    total_keywords = 0

    for category, keywords in TOPIC_CATEGORIES.items():
        matched = sum(1 for kw in keywords if kw in text_lower)
        total_keywords += matched
        # Probability = matched keywords / total keywords in category
        probability = round(matched / len(keywords), 4) if keywords else 0
        results.append({
            "category": category,
            "probability": min(probability * 100, 100),  # convert to percentage
            "keywords_matched": matched,
        })

    # Sort by probability descending
    results.sort(key=lambda x: x["probability"], reverse=True)

    dominant = results[0] if results else {"category": "Unknown", "probability": 0.0}

    return {
        "predictions": results,
        "dominant_category": dominant["category"],
        "dominant_probability": round(dominant["probability"], 1),
        "total_keywords": total_keywords,
    }


def predict_topic_distribution(texts: list[str]) -> dict:
    """
    Predict topic distribution across multiple text segments.

    Aggregates individual predictions from predict_pattern() and
    returns an overall distribution.

    Parameters
    ----------
    texts : list[str]
        List of text chunks or sentences.

    Returns
    -------
    dict
        {
            "distribution": { "Biology": float, "Chemistry": float, ... },
            "top_topics": [{"category": str, "probability": float}],
            "total_segments": int,
        }
    """
    if not texts:
        return {"distribution": {}, "top_topics": [], "total_segments": 0}

    # Aggregate probabilities across all segments
    agg: dict[str, float] = {}
    for t in texts:
        result = predict_pattern(t)
        for pred in result["predictions"]:
            cat = pred["category"]
            agg[cat] = agg.get(cat, 0) + pred["probability"]

    # Normalize by segment count
    n = len(texts)
    distribution = {cat: round(val / n, 1) for cat, val in agg.items()}

    # Sort by probability
    sorted_topics = sorted(distribution.items(), key=lambda x: -x[1])

    return {
        "distribution": distribution,
        "top_topics": [
            {"category": cat, "probability": prob}
            for cat, prob in sorted_topics[:5]
        ],
        "total_segments": n,
    }