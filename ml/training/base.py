"""
ExamMate AI — Base Training Pipeline
======================================

Abstract base class for all ML model training pipelines.

Provides:
    - Standard train/test split
    - Cross-validation support
    - Metrics logging
    - Model artifact serialization
    - Dataset validation
"""

import json
import os
import time
from abc import ABC, abstractmethod
from typing import Any, Optional

import numpy as np
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

from ml.config.settings import DEFAULT_TRAIN_SPLIT, DEFAULT_RANDOM_STATE, DEFAULT_CV_FOLDS
from ml.datasets.loader import Dataset
from ml.utils.serialization import ModelSerializer


class BaseTrainer(ABC):
    """
    Abstract base trainer for all ML models.

    Subclasses must implement:
        - _build_pipeline()  → return a sklearn-compatible Pipeline/estimator
        - _extract_features() → convert Dataset to feature matrix X, labels y

    Subclasses may override:
        - _evaluate()        → custom evaluation logic
        - _save_artifacts()   → custom serialization
    """

    def __init__(
        self,
        model_name: str,
        test_size: float = DEFAULT_TRAIN_SPLIT,
        random_state: int = DEFAULT_RANDOM_STATE,
        cv_folds: int = DEFAULT_CV_FOLDS,
    ):
        """
        Parameters
        ----------
        model_name : str
            Unique identifier for the model (e.g., "importance", "difficulty").
        test_size : float
            Proportion of data to hold out for testing.
        random_state : int
            Random seed for reproducibility.
        cv_folds : int
            Number of cross-validation folds.
        """
        self.model_name = model_name
        self.test_size = test_size
        self.random_state = random_state
        self.cv_folds = cv_folds

        self._pipeline = None
        self._is_trained = False
        self._metrics: dict = {}
        self._training_time: float = 0.0
        self._serializer = ModelSerializer(model_name)

    # ── Abstract methods ──────────────────────────────────────────

    @abstractmethod
    def _build_pipeline(self) -> Any:
        """Build and return a sklearn-compatible Pipeline or estimator."""
        ...

    @abstractmethod
    def _extract_features(self, dataset: Dataset) -> tuple[np.ndarray, np.ndarray]:
        """
        Convert a Dataset into feature matrix X and label vector y.

        Parameters
        ----------
        dataset : Dataset
            The loaded dataset.

        Returns
        -------
        tuple of (X, y) where X is feature matrix, y is label vector.
        """
        ...

    # ── Training ──────────────────────────────────────────────────

    def train(
        self,
        dataset: Dataset,
        use_cv: bool = True,
    ) -> dict:
        """
        Run the full training pipeline.

        Parameters
        ----------
        dataset : Dataset
            The dataset to train on.
        use_cv : bool
            If True, perform cross-validation in addition to hold-out test set.

        Returns
        -------
        dict of evaluation metrics.
        """
        if dataset.size < 10:
            raise ValueError(
                f"Dataset too small ({dataset.size} samples). Need at least 10."
            )

        # Build pipeline
        self._pipeline = self._build_pipeline()

        # Extract features
        X, y = self._extract_features(dataset)

        # Split
        # Determine if this is classification (discrete classes) or regression
        _n_unique = len(np.unique(y))
        _use_stratify = _n_unique > 1 and _n_unique <= 20 and X.shape[0] >= _n_unique * 2

        X_train, X_test, y_train, y_test = train_test_split(
            X, y,
            test_size=self.test_size,
            random_state=self.random_state,
            stratify=y if _use_stratify else None,
        )

        # Train
        start_time = time.time()
        self._pipeline.fit(X_train, y_train)
        self._training_time = time.time() - start_time
        self._is_trained = True

        # Evaluate
        self._metrics = self._evaluate(self._pipeline, X_test, y_test, X_train, y_train)

        # Cross-validation
        if use_cv and self.cv_folds > 1:
            try:
                cv_scores = cross_val_score(
                    self._pipeline, X, y,
                    cv=self.cv_folds,
                    scoring="accuracy" if self._is_classifier() else "r2",
                )
                self._metrics["cv_scores"] = {
                    "mean": round(float(cv_scores.mean()), 4),
                    "std": round(float(cv_scores.std()), 4),
                    "folds": cv_scores.tolist(),
                }
            except Exception:
                self._metrics["cv_scores"] = {"error": "Cross-validation failed"}

        # Save metrics
        self._save_metrics()

        return self._metrics

    # ── Evaluation ────────────────────────────────────────────────

    def _evaluate(
        self,
        pipeline: Any,
        X_test: np.ndarray,
        y_test: np.ndarray,
        X_train: np.ndarray,
        y_train: np.ndarray,
    ) -> dict:
        """
        Compute evaluation metrics.

        Override this method for custom evaluation logic.
        """
        metrics = {
            "model_name": self.model_name,
            "test_samples": int(X_test.shape[0]),
            "train_samples": int(X_train.shape[0]),
            "training_time_seconds": round(self._training_time, 2),
            "random_state": self.random_state,
        }

        if self._is_classifier():
            y_pred = pipeline.predict(X_test)
            metrics["accuracy"] = round(float(accuracy_score(y_test, y_pred)), 4)

            # Classification report as dict
            report = classification_report(
                y_test, y_pred,
                output_dict=True,
                zero_division=0,
            )
            metrics["classification_report"] = report

            # Confusion matrix
            cm = confusion_matrix(y_test, y_pred)
            metrics["confusion_matrix"] = cm.tolist()
            metrics["classes"] = [int(c) for c in pipeline.classes_]

        else:
            # Regression
            y_pred = pipeline.predict(X_test)
            from sklearn.metrics import mean_squared_error, r2_score
            mse = mean_squared_error(y_test, y_pred)
            r2 = r2_score(y_test, y_pred)
            metrics["mse"] = round(float(mse), 4)
            metrics["rmse"] = round(float(np.sqrt(mse)), 4)
            metrics["r2"] = round(float(r2), 4)

        return metrics

    def _is_classifier(self) -> bool:
        """Check if the pipeline contains a classifier."""
        if self._pipeline is None:
            return False
        from sklearn.base import is_classifier
        return is_classifier(self._pipeline)

    # ── Serialization ─────────────────────────────────────────────

    def save(self) -> dict:
        """
        Save trained model, pipeline, and metrics to disk.

        Returns
        -------
        dict with paths to saved artifacts.
        """
        if not self._is_trained or self._pipeline is None:
            raise RuntimeError("No trained model to save. Call train() first.")

        return self._serializer.save(
            pipeline=self._pipeline,
            metrics=self._metrics,
        )

    def load(self) -> Any:
        """
        Load a previously trained pipeline from disk.

        Returns
        -------
        The loaded sklearn Pipeline or estimator.
        """
        artifacts = self._serializer.load()
        self._pipeline = artifacts["pipeline"]
        self._metrics = artifacts.get("metrics", {})
        self._is_trained = True
        return self._pipeline

    def _save_metrics(self) -> None:
        """Save metrics to a JSON file alongside the model."""
        metrics_path = os.path.join(
            self._serializer.model_dir,
            "evaluation_metrics.json",
        )
        with open(metrics_path, "w", encoding="utf-8") as f:
            json.dump(self._metrics, f, indent=2)

    @property
    def metrics(self) -> dict:
        """Return the most recent evaluation metrics."""
        return self._metrics

    @property
    def is_trained(self) -> bool:
        """Check if the model has been trained."""
        return self._is_trained

    @property
    def training_time(self) -> float:
        """Return training time in seconds."""
        return self._training_time