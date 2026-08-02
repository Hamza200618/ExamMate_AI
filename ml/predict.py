"""
ExamMate AI — Prediction Utility Functions

Provides reusable functions to load the trained model and predict
topic importance levels from educational text.

Functions:
    load_model()       — Load model, vectorizer, and label encoder
    predict_importance() — Predict importance for a single text
    predict_batch()    — Predict importance for multiple texts
    get_confidence()   — Return prediction probabilities
"""

import json
import os
from typing import Optional

import joblib
import numpy as np

# ── Configuration ───────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(BASE_DIR, "models")

MODEL_PATH = os.path.join(MODELS_DIR, "importance_model.joblib")
VECTORIZER_PATH = os.path.join(MODELS_DIR, "tfidf_vectorizer.joblib")
ENCODER_PATH = os.path.join(MODELS_DIR, "label_encoder.joblib")
METRICS_PATH = os.path.join(MODELS_DIR, "evaluation_metrics.json")

# Cache for loaded artifacts (loaded once on first call)
_model = None
_vectorizer = None
_encoder = None


# ── Model loading (lazy / cached) ──────────────────────────────────
def load_model():
    """
    Lazy-load and cache the model, vectorizer, and label encoder.

    Returns (model, vectorizer, label_encoder).
    Raises FileNotFoundError if any artifact is missing.
    """
    global _model, _vectorizer, _encoder

    if _model is not None and _vectorizer is not None and _encoder is not None:
        return _model, _vectorizer, _encoder

    for path, name in [
        (MODEL_PATH, "Model"),
        (VECTORIZER_PATH, "Vectorizer"),
        (ENCODER_PATH, "Label encoder"),
    ]:
        if not os.path.exists(path):
            raise FileNotFoundError(
                f"{name} not found at {path}. Run ml/train.py first."
            )

    _model = joblib.load(MODEL_PATH)
    _vectorizer = joblib.load(VECTORIZER_PATH)
    _encoder = joblib.load(ENCODER_PATH)

    return _model, _vectorizer, _encoder


# ── Single prediction ──────────────────────────────────────────────
def predict_importance(text: str) -> dict:
    """
    Predict the importance level of a single educational text.

    Parameters
    ----------
    text : str
        The educational text / topic sentence to classify.

    Returns
    -------
    dict
        {
            "importance": "High" | "Medium" | "Low",
            "confidence": float,          # probability of predicted class
            "probabilities": {
                "High": float,
                "Medium": float,
                "Low": float
            },
            "text": str                   # original input text
        }
    """
    from ml.train import preprocess_text_nltk

    model, vectorizer, encoder = load_model()

    # Preprocess with NLTK (same pipeline as training)
    cleaned = preprocess_text_nltk(text)

    # Vectorize
    X = vectorizer.transform([cleaned])

    # Predict
    pred_idx = model.predict(X)[0]
    probs = model.predict_proba(X)[0]

    importance = encoder.inverse_transform([pred_idx])[0]
    confidence = float(probs[pred_idx])
    class_probs = {
        cls: float(probs[i]) for i, cls in enumerate(encoder.classes_)
    }

    return {
        "importance": importance,
        "confidence": round(confidence, 4),
        "probabilities": class_probs,
        "text": text,
    }


# ── Batch prediction ───────────────────────────────────────────────
def predict_batch(texts: list[str]) -> list[dict]:
    """
    Predict importance for multiple texts.

    Parameters
    ----------
    texts : list[str]
        List of educational texts / topic sentences.

    Returns
    -------
    list[dict]
        List of results from ``predict_importance()``.
    """
    return [predict_importance(t) for t in texts]


# ── Get evaluation metrics ─────────────────────────────────────────
def get_metrics() -> dict:
    """
    Load the saved evaluation metrics JSON.

    Returns
    -------
    dict
        Metrics data with accuracy, classification_report, etc.
        Returns an empty dict if the file does not exist.
    """
    if not os.path.exists(METRICS_PATH):
        return {}
    with open(METRICS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


# ── Quick test / demo ──────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 55)
    print("  ExamMate AI — Importance Prediction Demo")
    print("=" * 55)

    test_texts = [
        "Photosynthesis converts light energy into chemical energy in chloroplasts",
        "The American Revolution began in 1775 and ended in 1783",
        "Water freezes at 0 degrees Celsius and boils at 100 degrees Celsius",
        "DNA replication occurs during the S phase producing identical copies",
    ]

    for t in test_texts:
        try:
            result = predict_importance(t)
            print(f"\nText: {t}")
            print(f"  → Importance: {result['importance']} (confidence: {result['confidence']:.1%})")
            print(f"    Probs: {result['probabilities']}")
        except FileNotFoundError as e:
            print(f"\n[ERROR] {e}")
            break
        except Exception as e:
            print(f"\n[ERROR] Prediction failed: {e}")
            break