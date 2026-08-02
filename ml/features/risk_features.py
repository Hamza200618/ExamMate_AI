"""
ExamMate AI — Student Risk Feature Extraction
================================================

Extracts 7 features from quiz history for predicting student risk level.

Features:
    1. readiness          — Current exam readiness score (0-100)
    2. quiz_consistency   — Inverse CV of quiz scores (0-1)
    3. weak_topics        — Number of unique weak topics
    4. avg_quiz_score     — Average percentage across all quizzes
    5. study_frequency    — Average quizzes per week
    6. missed_quizzes     — Estimated missed/consecutive low scores
    7. response_time      — Average seconds per question
"""

import json
import statistics
from datetime import datetime, timedelta
from typing import Any


class RiskFeatureExtractor:
    """
    Extract risk-prediction features from a list of QuizResult objects.

    Produces a 7-dimensional feature vector for the
    Student Risk Predictor (RandomForestClassifier).

    Usage:
        extractor = RiskFeatureExtractor()
        features = extractor.extract(quiz_results_list)
    """

    def extract(self, quiz_results: list) -> dict:
        """
        Extract all 7 risk features from a user's quiz history.

        Parameters
        ----------
        quiz_results : list
            List of QuizResult model instances.

        Returns
        -------
        dict with all 7 feature keys + metadata.
        """
        if not quiz_results:
            return self._empty_features()

        # Sort safely: convert all to string or use index as fallback
        def _safe_sort_key(r):
            val = getattr(r, "attempted_at", None)
            if val is None:
                return ""
            return str(val)
        sorted_results = sorted(quiz_results, key=_safe_sort_key)

        total = len(sorted_results)

        # 1. Readiness (0-100)
        readiness = self._compute_readiness(sorted_results)

        # 2. Quiz consistency (0-1)
        all_scores = [
            getattr(r, "percentage", 0) or 0
            for r in sorted_results
        ]
        consistency = self._compute_consistency(all_scores)

        # 3. Weak topics count
        weak_count = self._count_weak_topics(sorted_results)

        # 4. Average quiz score
        avg_score = statistics.mean(all_scores) if all_scores else 0.0

        # 5. Study frequency (quizzes per week)
        frequency = self._compute_frequency(sorted_results)

        # 6. Missed quizzes (consecutive low scores or gaps)
        missed = self._compute_missed(sorted_results)

        # 7. Response time (avg seconds per question)
        response_time = self._compute_response_time(sorted_results)

        return {
            "readiness": round(readiness, 2),
            "quiz_consistency": round(consistency, 4),
            "weak_topics": float(weak_count),
            "avg_quiz_score": round(avg_score, 2),
            "study_frequency": round(frequency, 4),
            "missed_quizzes": float(missed),
            "response_time": round(response_time, 2),
            "_total_quizzes": total,
        }

    # ── Feature computations ──────────────────────────────────────

    def _compute_readiness(self, sorted_results: list) -> float:
        """Compute readiness as weighted composite of recent performance."""
        if not sorted_results:
            return 0.0

        # Weight recent quizzes more heavily
        weights = [1 + i * 0.5 for i in range(len(sorted_results))]
        total_weight = sum(weights)

        weighted_sum = sum(
            (getattr(r, "percentage", 0) or 0) * w
            for r, w in zip(sorted_results, weights)
        )
        return weighted_sum / total_weight if total_weight > 0 else 0.0

    def _compute_consistency(self, scores: list[float]) -> float:
        """Inverse CV: 0 = inconsistent, 1 = perfectly consistent."""
        if len(scores) < 2:
            return 1.0
        mean = statistics.mean(scores)
        if mean == 0:
            return 0.0
        try:
            stdev = statistics.stdev(scores)
        except statistics.StatisticsError:
            return 1.0
        cv = stdev / mean
        return max(0.0, min(1.0, 1.0 - cv))

    def _count_weak_topics(self, sorted_results: list) -> int:
        """Count unique weak topics across all quizzes."""
        weak_set = set()
        for r in sorted_results:
            wa = getattr(r, "weak_areas", None)
            if wa:
                try:
                    areas = json.loads(wa) if isinstance(wa, str) else wa
                    if isinstance(areas, list):
                        for area in areas:
                            weak_set.add(str(area)[:80])
                except (json.JSONDecodeError, TypeError):
                    pass
        return len(weak_set)

    def _compute_frequency(self, sorted_results: list) -> float:
        """Compute average quizzes per week."""
        if len(sorted_results) < 2:
            return float(len(sorted_results))

        first_date = getattr(sorted_results[0], "attempted_at", None)
        last_date = getattr(sorted_results[-1], "attempted_at", None)

        if not first_date or not last_date:
            return float(len(sorted_results))

        days_span = max((last_date - first_date).days, 1)
        weeks = days_span / 7.0
        return len(sorted_results) / weeks if weeks > 0 else 0.0

    def _compute_missed(self, sorted_results: list) -> int:
        """Estimate missed/poor quiz opportunities."""
        missed = 0

        # Count quizzes below 40% as "missed"
        for r in sorted_results:
            pct = getattr(r, "percentage", 0) or 0
            if pct < 40:
                missed += 1

        # Count gaps > 7 days as missed opportunities
        for i in range(1, len(sorted_results)):
            prev_date = getattr(sorted_results[i - 1], "attempted_at", None)
            curr_date = getattr(sorted_results[i], "attempted_at", None)
            if prev_date and curr_date:
                gap_days = (curr_date - prev_date).days
                if gap_days > 7:
                    missed += gap_days // 7

        return missed

    def _compute_response_time(self, sorted_results: list) -> float:
        """Average response time per question across all quizzes."""
        times = []
        for r in sorted_results:
            time_taken = getattr(r, "time_taken", None)
            total_q = getattr(r, "total_questions", 0) or 0
            if time_taken and total_q > 0:
                times.append(time_taken / total_q)

        return statistics.mean(times) if times else 0.0

    # ── Empty / vector utilities ─────────────────────────────────

    def _empty_features(self) -> dict:
        return {
            "readiness": 0.0,
            "quiz_consistency": 0.0,
            "weak_topics": 0.0,
            "avg_quiz_score": 0.0,
            "study_frequency": 0.0,
            "missed_quizzes": 0.0,
            "response_time": 0.0,
            "_total_quizzes": 0,
        }

    FEATURE_KEYS = [
        "readiness",
        "quiz_consistency",
        "weak_topics",
        "avg_quiz_score",
        "study_frequency",
        "missed_quizzes",
        "response_time",
    ]

    def to_vector(self, features: dict) -> list[float]:
        return [features.get(k, 0.0) for k in self.FEATURE_KEYS]