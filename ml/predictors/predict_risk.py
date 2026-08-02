"""
ExamMate AI — Student Risk Predictor
=======================================

Predicts student risk level (Low, Medium, High) from quiz performance.

Output:
    - risk_level: "Low", "Medium", or "High"
    - confidence: 0-100
    - recommendation: human-readable advice string

Usage:
    predictor = RiskPredictor()
    result = predictor.predict_for_user(quiz_results_list)
"""

from typing import Any, Optional

import numpy as np

from ml.features.risk_features import RiskFeatureExtractor
from ml.predictors.base import BasePredictor
from ml.training.train_risk import RiskTrainer


class RiskPredictor(BasePredictor):
    """
    Predict student risk level from quiz history.

    Wraps BasePredictor with risk-specific output formatting.
    """

    def __init__(self, lazy_load: bool = True):
        super().__init__(model_name="risk", lazy_load=lazy_load)
        self._extractor = RiskFeatureExtractor()

    def _preprocess(self, raw_input: Any) -> np.ndarray:
        """Convert QuizResult list into 7-feature vector."""
        if isinstance(raw_input, list) and len(raw_input) > 0:
            first = raw_input[0]
            if hasattr(first, "score") or hasattr(first, "percentage"):
                features = self._extractor.extract(raw_input)
                return np.array([self._extractor.to_vector(features)])
            elif isinstance(first, list):
                vectors = []
                for user_results in raw_input:
                    feat = self._extractor.extract(user_results)
                    vectors.append(self._extractor.to_vector(feat))
                return np.array(vectors)
        features = self._extractor._empty_features()
        return np.array([self._extractor.to_vector(features)])

    def _format_output(
        self,
        predictions: np.ndarray,
        probabilities: Optional[np.ndarray],
        raw_input: Any,
    ) -> dict | list[dict]:
        """Format predictions into risk result dicts."""
        if predictions.ndim == 0:
            predictions = np.array([predictions])

        results = []
        for i, pred in enumerate(predictions):
            level = int(pred)
            label = RiskTrainer.risk_level_to_label(level)

            # Confidence from probability vector
            confidence = 0.0
            if probabilities is not None and i < probabilities.shape[0]:
                confidence = round(float(probabilities[i][level]) * 100, 1)

            # Extract features for recommendation
            features = {}
            if isinstance(raw_input, list) and len(raw_input) > 0:
                first = raw_input[0]
                if hasattr(first, "score"):
                    features = self._extractor.extract(raw_input)
                elif isinstance(first, list) and i < len(raw_input):
                    features = self._extractor.extract(raw_input[i])

            recommendation = RiskTrainer.generate_recommendation(label, features)

            results.append({
                "risk_level": label,
                "confidence": confidence,
                "recommendation": recommendation,
            })

        if isinstance(raw_input, list) and len(raw_input) > 0:
            first = raw_input[0]
            if hasattr(first, "score") or hasattr(first, "percentage"):
                return results[0]

        return results

    def predict_for_user(self, quiz_results: list) -> dict:
        """Convenience: predict risk for a single user."""
        return self.predict(quiz_results)