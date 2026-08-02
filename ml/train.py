"""
ExamMate AI — Model Training Script

Trains a text classification model to predict topic importance
levels (High, Medium, Low) from educational text.

Pipeline:
    1. Load CSV dataset
    2. Preprocess text using NLTK (tokenise, stopword removal, lemmatise)
    3. Convert text to TF-IDF feature vectors
    4. Train a Logistic Regression classifier
    5. Evaluate on held-out test set
    6. Generate confusion matrix plot
    7. Save model + vectorizer + label encoder with joblib

Usage:
    python ml/train.py
"""

import csv
import json
import os
import re
import sys
import warnings

# ── Third-party imports ──────────────────────────────────────────────
import joblib
import matplotlib
matplotlib.use("Agg")  # non-interactive backend for saving plots
import matplotlib.pyplot as plt
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    ConfusionMatrixDisplay,
    accuracy_score,
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder

warnings.filterwarnings("ignore")

# ── NLTK setup ──────────────────────────────────────────────────────
import nltk

NLTK_DATA_DIR = os.path.join(os.path.dirname(__file__), "nltk_data")
os.makedirs(NLTK_DATA_DIR, exist_ok=True)

# Download required NLTK resources silently
nltk.data.path.insert(0, NLTK_DATA_DIR)
for resource in ["punkt_tab", "stopwords", "wordnet"]:
    try:
        nltk.data.find(resource)
    except LookupError:
        nltk.download(resource, download_dir=NLTK_DATA_DIR, quiet=True)

from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer
from nltk.tokenize import word_tokenize

# ── Configuration ───────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATASET_PATH = os.path.join(BASE_DIR, "dataset.csv")
MODELS_DIR = os.path.join(BASE_DIR, "models")
PLOTS_DIR = os.path.join(BASE_DIR, "plots")
os.makedirs(MODELS_DIR, exist_ok=True)
os.makedirs(PLOTS_DIR, exist_ok=True)

# Model files
MODEL_PATH = os.path.join(MODELS_DIR, "importance_model.joblib")
VECTORIZER_PATH = os.path.join(MODELS_DIR, "tfidf_vectorizer.joblib")
ENCODER_PATH = os.path.join(MODELS_DIR, "label_encoder.joblib")
METRICS_PATH = os.path.join(MODELS_DIR, "evaluation_metrics.json")

# ── NLTK Text Preprocessing ─────────────────────────────────────────
_stop_words = set(stopwords.words("english"))
_lemmatizer = WordNetLemmatizer()


def preprocess_text_nltk(text: str) -> str:
    """
    Clean and normalise *text* using NLTK.
    
    Steps:
        1. Lowercase
        2. Remove punctuation / special characters
        3. Tokenise with NLTK word_tokenize
        4. Remove stopwords
        5. Lemmatise each token
        6. Rejoin into a single string
    """
    # Lowercase
    text = text.lower()
    # Remove punctuation and digits (keep only alphabetic + spaces)
    text = re.sub(r"[^a-z\s]", "", text)
    # Collapse whitespace
    text = re.sub(r"\s+", " ", text).strip()

    # Tokenise
    tokens = word_tokenize(text)

    # Remove stopwords + short tokens, then lemmatise
    cleaned = [
        _lemmatizer.lemmatize(t)
        for t in tokens
        if t not in _stop_words and len(t) > 2
    ]

    return " ".join(cleaned)


# ── Data loading ────────────────────────────────────────────────────
def load_dataset(path: str) -> tuple[list[str], list[str]]:
    """Load texts and labels from the CSV dataset."""
    texts: list[str] = []
    labels: list[str] = []

    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            text = row.get("text", "").strip()
            label = row.get("importance", "").strip()
            if text and label:
                texts.append(text)
                labels.append(label)

    print(f"[INFO] Loaded {len(texts)} samples from {path}")
    print(f"[INFO] Class distribution: {dict(zip(*np.unique(labels, return_counts=True)))}")
    return texts, labels


# ── Training ─────────────────────────────────────────────────────────
def train():
    """Run the full training pipeline."""

    # 1. Load data
    texts, labels = load_dataset(DATASET_PATH)

    if len(texts) < 10:
        print("[ERROR] Dataset too small. Need at least 10 samples.")
        sys.exit(1)

    # 2. Preprocess texts with NLTK
    print("[INFO] Preprocessing texts with NLTK...")
    processed_texts = [preprocess_text_nltk(t) for t in texts]
    print(f"      Sample (raw):    {texts[0][:80]}...")
    print(f"      Sample (cleaned): {processed_texts[0][:80]}...")

    # 3. Encode labels
    label_encoder = LabelEncoder()
    y = label_encoder.fit_transform(labels)
    print(f"[INFO] Label mapping: {dict(zip(label_encoder.classes_, label_encoder.transform(label_encoder.classes_)))}")

    # 4. TF-IDF vectorization
    print("[INFO] Computing TF-IDF features...")
    vectorizer = TfidfVectorizer(
        max_features=2000,
        ngram_range=(1, 2),       # unigrams + bigrams
        min_df=2,
        max_df=0.85,
    )
    X = vectorizer.fit_transform(processed_texts)
    print(f"      TF-IDF matrix shape: {X.shape}")

    # 5. Train / test split (80/20, stratified)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    print(f"[INFO] Train samples: {X_train.shape[0]}, Test samples: {X_test.shape[0]}")

    # 6. Train Logistic Regression classifier
    print("[INFO] Training Logistic Regression model...")
    model = LogisticRegression(
        C=1.0,
        solver="lbfgs",
        max_iter=1000,
        random_state=42,
    )
    model.fit(X_train, y_train)

    # 7. Evaluate
    y_pred = model.predict(X_test)
    accuracy = accuracy_score(y_test, y_pred)
    print(f"\n{'='*50}")
    print(f"  ACCURACY: {accuracy:.2%}")
    print(f"{'='*50}")
    print("\nClassification Report:")
    print(classification_report(
        y_test, y_pred,
        target_names=label_encoder.classes_,
        zero_division=0,
    ))

    # 8. Confusion matrix
    cm = confusion_matrix(y_test, y_pred)
    print("Confusion Matrix:")
    print(cm)

    fig, ax = plt.subplots(figsize=(6, 5))
    disp = ConfusionMatrixDisplay(
        confusion_matrix=cm,
        display_labels=label_encoder.classes_,
    )
    disp.plot(ax=ax, cmap="Blues", values_format="d")
    ax.set_title(f"Topic Importance Classification\nAccuracy: {accuracy:.1%}")
    plt.tight_layout()
    cm_path = os.path.join(PLOTS_DIR, "confusion_matrix.png")
    fig.savefig(cm_path, dpi=120)
    plt.close(fig)
    print(f"[INFO] Confusion matrix saved to {cm_path}")

    # 9. Per-class metrics for the report
    report_dict = classification_report(
        y_test, y_pred,
        target_names=label_encoder.classes_,
        output_dict=True,
        zero_division=0,
    )

    metrics = {
        "accuracy": round(accuracy, 4),
        "classification_report": report_dict,
        "confusion_matrix": cm.tolist(),
        "classes": label_encoder.classes_.tolist(),
        "test_samples": int(X_test.shape[0]),
        "train_samples": int(X_train.shape[0]),
        "total_samples": len(texts),
        "features": X.shape[1],
    }

    with open(METRICS_PATH, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)
    print(f"[INFO] Metrics saved to {METRICS_PATH}")

    # 10. Save model artifacts with joblib
    joblib.dump(model, MODEL_PATH)
    print(f"[INFO] Model saved to {MODEL_PATH}")

    joblib.dump(vectorizer, VECTORIZER_PATH)
    print(f"[INFO] Vectorizer saved to {VECTORIZER_PATH}")

    joblib.dump(label_encoder, ENCODER_PATH)
    print(f"[INFO] Label encoder saved to {ENCODER_PATH}")

    print("\n[INFO] Training complete!")
    return model, vectorizer, label_encoder, metrics


# ── Main ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    train()