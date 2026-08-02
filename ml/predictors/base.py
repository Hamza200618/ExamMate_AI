"""
ExamMate AI — Base Predictor
===============================

Abstract base class for all ML model prediction services.

Provides:
    - Lazy-loaded model pipeline
    - Single text prediction
    - Batch prediction
    - Confidence/probability extraction
    - Legacy V1 compatibility bridge
"""

from abc import ABC, abstractmethod
from typing import Any, Optional

import numpy as np

from ml.config.settings import MODEL_REGISTRY
from ml.utils.serialization import ModelSerializer


class BasePredictor(ABC):
    """
    Abstract base predictor for all ML models.

    Subclasses must implement:
        - _preprocess()     → convert raw input into model-ready features
        - _format_output()  → convert model output into user-friendly dict

    Usage:
        class ImportancePredictor(BasePredictor):
            def _preprocess(self, text):
                return vectorizer.transform([text])

            def _format_output(self, pred_idx, probs, encoder, raw_input):
                return {
                    "importance": encoder.inverse_transform([pred_idx])[0],
                    "confidence": float(probs[pred_idx]),
                    "probabilities": {
                        cls: float(probs[i])
                        for i, cls in enumerate(encoder.classes_)
                    },
                }
    """

    def __init__(self, model_name: str, lazy_load: bool = True):
        """
        Parameters
        ----------
        model_name : str
            Unique identifier matching the training model_name.
        lazy_load : bool
            If True, model is loaded on first prediction (not at init).
        """
        self.model_name = model_name
        self._serializer = ModelSerializer(model_name)
        self._pipeline: Optional[Any] = None
        self._is_loaded = False

        if not lazy_load:
            self._ensure_loaded()

    # ── Abstract methods ──────────────────────────────────────────

    @abstractmethod
    def _preprocess(self, raw_input: Any) -> np.ndarray:
        """
        Convert raw input into a feature matrix for the model.

        Parameters
        ----------
        raw_input : Any
            Raw user input (e.g., text string, feature dict).

        Returns
        -------
        np.ndarray of shape (n_samples, n_features).
        """
        ...

    @abstractmethod
    def _format_output(
        self,
        predictions: np.ndarray,
        probabilities: Optional[np.ndarray],
        raw_input: Any,
    ) -> dict | list[dict]:
        """
        Convert model predictions into user-friendly output dict.

        Parameters
        ----------
        predictions : np.ndarray
            Model prediction results.
        probabilities : np.ndarray or None
            Prediction probabilities (if available).
        raw_input : Any
            The original input (for referencing in output).

        Returns
        -------
        dict or list[dict]
            Formatted prediction result(s).
        """
        ...

    # ── Model loading ─────────────────────────────────────────────

    def _ensure_loaded(self) -> None:
        """Load the pipeline from disk if not already loaded."""
        if self._is_loaded:
            return

        try:
            artifacts = self._serializer.load()
            self._pipeline = artifacts["pipeline"]
            self._is_loaded = True
        except FileNotFoundError:
            raise FileNotFoundError(
                f"Model '{self.model_name}' not found. "
                f"Run the training pipeline first."
            )

    # ── Prediction ────────────────────────────────────────────────

    def predict(self, raw_input: Any) -> dict | list[dict]:
        """
        Predict for a single input or batch of inputs.

        Parameters
        ----------
        raw_input : Any
            Single input (str) or list of inputs (list[str]).

        Returns
        -------
        dict for single input, list[dict] for batch.
        """
        self._ensure_loaded()

        is_batch = isinstance(raw_input, list)
        inputs = raw_input if is_batch else [raw_input]

        # Preprocess
        X = self._preprocess(inputs)

        # Predict
        predictions = self._pipeline.predict(X)

        # Probabilities
        probabilities = None
        if hasattr(self._pipeline, "predict_proba"):
            try:
                probabilities = self._pipeline.predict_proba(X)
            except Exception:
                pass

        # Format outputs
        results = self._format_output(predictions, probabilities, inputs)

        return results if is_batch else results[0]

    def predict_batch(self, inputs: list[Any]) -> list[dict]:
        """
        Convenience method for batch prediction.

        Parameters
        ----------
        inputs : list[Any]
            List of raw inputs.

        Returns
        -------
        list[dict]
            List of formatted prediction results.
        """
        result = self.predict(inputs)
        assert isinstance(result, list), "predict_batch expects list input"
        return result

    # ── Pipeline access ──────────────────────────────────────────

    @property
    def pipeline(self) -> Any:
        """Access the underlying sklearn Pipeline."""
        self._ensure_loaded()
        return self._pipeline

    @property
    def is_loaded(self) -> bool:
        """Check if the model is currently loaded in memory."""
        return self._is_loaded

    def reload(self) -> None:
        """Force reload the model from disk (clears cache)."""
        self._pipeline = None
        self._is_loaded = False
        self._ensure_loaded()

    # ── Registry info ────────────────────────────────────────────

    @property
    def registry_info(self) -> dict:
        """Return model metadata from the registry."""
        return MODEL_REGISTRY.get(self.model_name, {
            "name": self.model_name,
            "version": "unknown",
            "type": "unknown",
        })