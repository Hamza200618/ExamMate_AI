"""
ExamMate AI — Machine Learning Module
======================================

V2 modular ML infrastructure with reusable base classes and utilities.

Architecture:
    config/         — ML configuration (paths, defaults)
    preprocessing/  — Text cleaning, tokenization, feature extraction
    features/       — Feature engineering (text, quiz, temporal)
    datasets/       — Dataset loading and management
    training/       — Training pipeline base classes
    predictors/     — Prediction base classes
    evaluation/     — Metrics, cross-validation, reporting
    utils/          — Serialization, model registry, common helpers
    models/         — Trained model artifacts (versioned)

Preserved V1 files (unchanged):
    train.py             — Original importance training pipeline
    predict.py           — Original importance prediction module
    predict_pattern.py   — Original topic pattern predictor
    dataset.csv          — Original training dataset
    nltk_data/           — Original NLTK resources
    plots/               — Original evaluation plots

Usage:
    from ml.base import BaseModel
    from ml.predictors.base import BasePredictor
    from ml.training.base import BaseTrainer
    from ml.utils.serialization import ModelSerializer
"""

__version__ = "2.0.0"
__all__ = []