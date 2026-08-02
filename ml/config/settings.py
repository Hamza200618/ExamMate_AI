"""
ExamMate AI — ML Configuration
================================

Central configuration for all ML models, paths, and defaults.
Single source of truth for hyperparameters and file locations.
"""

import os

# ── Base paths ─────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ── Subdirectory paths ─────────────────────────────────────────────
DATASETS_DIR = os.path.join(BASE_DIR, "datasets")
MODELS_DIR = os.path.join(BASE_DIR, "models")
PLOTS_DIR = os.path.join(BASE_DIR, "plots")
NLTK_DATA_DIR = os.path.join(BASE_DIR, "nltk_data")

# Ensure required directories exist
for _dir in [DATASETS_DIR, MODELS_DIR, PLOTS_DIR, NLTK_DATA_DIR]:
    os.makedirs(_dir, exist_ok=True)

# ── Legacy V1 paths (preserved) ───────────────────────────────────
LEGACY_MODEL_PATH = os.path.join(BASE_DIR, "models", "importance_model.joblib")
LEGACY_VECTORIZER_PATH = os.path.join(BASE_DIR, "models", "tfidf_vectorizer.joblib")
LEGACY_ENCODER_PATH = os.path.join(BASE_DIR, "models", "label_encoder.joblib")
LEGACY_METRICS_PATH = os.path.join(BASE_DIR, "models", "evaluation_metrics.json")
LEGACY_DATASET_PATH = os.path.join(BASE_DIR, "dataset.csv")

# ─── Default training hyperparameters ─────────────────────────────
DEFAULT_TRAIN_SPLIT = 0.2
DEFAULT_RANDOM_STATE = 42
DEFAULT_CV_FOLDS = 5

# ── TF-IDF defaults ───────────────────────────────────────────────
TFIDF_DEFAULTS = {
    "max_features": 2000,
    "ngram_range": (1, 2),
    "min_df": 2,
    "max_df": 0.85,
}

# ── Text preprocessing defaults ───────────────────────────────────
TEXT_DEFAULTS = {
    "min_token_length": 2,
    "remove_stopwords": True,
    "language": "english",
}

# ── Chunking defaults ─────────────────────────────────────────────
CHUNK_DEFAULTS = {
    "chunk_size": 300,
    "chunk_overlap": 30,
}

# ── Model registry ────────────────────────────────────────────────
MODEL_REGISTRY = {
    "importance": {
        "name": "Topic Importance Classifier",
        "version": "1.0.0",
        "type": "classifier",
        "classes": ["High", "Medium", "Low"],
        "algorithm": "LogisticRegression",
        "legacy": True,
    },
    "difficulty": {
        "name": "Question Difficulty Predictor",
        "version": "2.0.0",
        "type": "regressor",
        "algorithm": "not_yet_trained",
        "legacy": False,
    },
    "knowledge_tracing": {
        "name": "Student Knowledge Tracer",
        "version": "2.0.0",
        "type": "classifier",
        "algorithm": "not_yet_trained",
        "legacy": False,
    },
}