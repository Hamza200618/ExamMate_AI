"""
ExamMate AI — Exam Performance Predictor
===========================================

Predicts exam readiness from quiz performance features.

Output:
    - readiness_score (0-100): How prepared the student is
    - predicted_marks (x/100): Expected exam marks
    - predicted_grade (A+, A, B, etc.): Expected grade
    - confidence (0-100): Confidence in the prediction
    - feature_breakdown: Per-feature contribution analysis

Usage:
    predictor = PerformancePredictor()
    result = predictor.predict_for_user(quiz_results_list)

    # result = {
    #     "readiness": 84,
    #     "predicted_marks": 82,
    #     "predicted_grade": "A-",
    #     "confidence": 90,
    #     "feature_breakdown": {...},
    # }
"""

from typing import Any, Optional

import numpy as np

from ml.features.performance_features import PerformanceFeatureExtractor
from ml.predictors.base import BasePredictor
from ml.training.train_performance import PerformanceTrainer


class PerformancePredictor(BasePredictor):
    """
    Predict exam readiness from a student's quiz history.

    Wraps BasePredictor with domain-specific logic for computing
    readiness, marks, grade, and confidence.

    Usage:
        predictor = PerformancePredictor()
        result = predictor.predict_for_user(quiz_results_list)
    """

    def __init__(self, lazy_load: bool = True):
        super().__init__(model_name="performance", lazy_load=lazy_load)
        self._extractor = PerformanceFeatureExtractor()

    # ── Required abstract implementations ─────────────────────────

    def _preprocess(self, raw_input: Any) -> np.ndarray:
        """
        Convert a list of QuizResult objects into a feature vector.

        Parameters
        ----------
        raw_input : list
            List of QuizResult instances or list of lists of QuizResult instances.

        Returns
        -------
        np.ndarray of shape (n_samples, 16).
        """
        # Handle both single user and batch
        if isinstance(raw_input, list) and len(raw_input) > 0:
            # Check if it's a list of QuizResults (single user) or list of lists (batch)
            first = raw_input[0]
            if hasattr(first, "score") or hasattr(first, "percentage"):
                # Single user's quiz results
                features = self._extractor.extract(raw_input)
                return np.array([self._extractor.to_vector(features)])
            elif isinstance(first, list):
                # Batch: list of lists of QuizResults
                vectors = []
                for user_results in raw_input:
                    feat = self._extractor.extract(user_results)
                    vectors.append(self._extractor.to_vector(feat))
                return np.array(vectors)

        # Fallback: empty
        features = self._extractor._empty_features()
        return np.array([self._extractor.to_vector(features)])

    def _format_output(
        self,
        predictions: np.ndarray,
        probabilities: Optional[np.ndarray],
        raw_input: Any,
    ) -> dict | list[dict]:
        """
        Format raw predictions into user-friendly results.

        Parameters
        ----------
        predictions : np.ndarray
            Raw readiness scores (0-100).
        probabilities : np.ndarray or None
            Not used for regression.
        raw_input : Any
            Original input (for feature extraction).

        Returns
        -------
        dict or list[dict] with readiness, marks, grade, confidence.
        """
        if predictions.ndim == 0:
            predictions = np.array([predictions])

        results = []
        for i, pred in enumerate(predictions):
            readiness = round(float(np.clip(pred, 0, 100)), 1)

            # Compute confidence based on feature completeness
            confidence = self._compute_confidence(raw_input, i)

            # Predicted marks scale with readiness
            marks = int(round(readiness * 0.85 + 8))

            # Grade
            grade = PerformanceTrainer.score_to_grade(readiness)

            results.append({
                "readiness": readiness,
                "predicted_marks": min(marks, 100),
                "predicted_grade": grade,
                "confidence": confidence,
            })

        # If single input, return single dict
        if isinstance(raw_input, list) and len(raw_input) > 0:
            first = raw_input[0]
            if hasattr(first, "score") or hasattr(first, "percentage"):
                return results[0]

        return results

    # ── Confidence computation ────────────────────────────────────

    def _compute_confidence(self, raw_input: Any, index: int) -> float:
        """
        Compute confidence score (0-100) based on data quality.

        Factors:
            - Quiz count (more = higher confidence)
            - Feature variance (more varied data = higher confidence)
            - Recency (recent data = higher confidence)
        """
        # Extract the relevant quiz results
        quiz_results = raw_input
        if isinstance(raw_input, list) and len(raw_input) > 0:
            first = raw_input[0]
            if isinstance(first, list):
                quiz_results = raw_input[index] if index < len(raw_input) else []
        else:
            quiz_results = []

        if not quiz_results:
            return 0.0

        count = len(quiz_results)
        if count == 0:
            return 0.0

        # Factor 1: Quiz count (0-50 points)
        count_score = min(count / 20, 1.0) * 50

        # Factor 2: Score spread (0-30 points)
        scores = [
            getattr(r, "percentage", 0) or 0
            for r in quiz_results
        ]
        if len(scores) >= 2:
            spread = (max(scores) - min(scores)) / 100.0
            spread_score = spread * 30
        else:
            spread_score = 15  # Neutral

        # Factor 3: Recency (0-20 points)
        import datetime
        now = datetime.datetime.utcnow()
        recent_count = 0
        for r in quiz_results:
            attempted = getattr(r, "attempted_at", None)
            if attempted:
                days_ago = (now - attempted).days
                if days_ago <= 7:
                    recent_count += 1
        recency_score = min(recent_count / max(count, 1) * 20, 20)

        total = count_score + spread_score + recency_score
        return round(min(total, 100), 1)

    # ── Public convenience method ─────────────────────────────────

    def predict_for_user(self, quiz_results: list) -> dict:
        """
        Predict exam readiness for a single user.

        Parameters
        ----------
        quiz_results : list
            List of QuizResult model instances for the user.

        Returns
        -------
        dict with readiness, predicted_marks, predicted_grade, confidence.
        """
        return self.predict(quiz_results)

    def get_feature_breakdown(self, quiz_results: list) -> dict:
        """
        Get a breakdown of all extracted features for debugging/display.

        Parameters
        ----------
        quiz_results : list
            List of QuizResult model instances.

        Returns
        -------
        dict of all 16 features with their values.
        """
        features = self._extractor.extract(quiz_results)
        return {
            k: v for k, v in features.items()
            if not k.startswith("_")
        }