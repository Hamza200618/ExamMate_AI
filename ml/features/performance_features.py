"""
ExamMate AI — Exam Performance Feature Extraction
====================================================

Extracts feature vectors from quiz history for training the
Exam Performance Prediction model.

16 Features:
    1.  quiz_score          — Latest quiz raw score
    2.  percentage          — Latest quiz percentage
    3.  accuracy            — Accuracy as decimal (0-1)
    4.  total_questions     — Number of questions in latest quiz
    5.  correct_answers     — Correct count
    6.  wrong_answers       — Incorrect count
    7.  avg_response_time   — Average seconds per question
    8.  total_quiz_time     — Total seconds spent on latest quiz
    9.  quiz_difficulty     — Average difficulty across all questions (0-1)
    10. weak_topics_count   — Number of unique weak areas identified
    11. strong_topics_count — Number of topics with >80% avg score
    12. previous_quiz_scores — Rolling average of last 3 quiz scores
    13. improvement_trend   — Slope of last 5 quiz scores (-1 to 1)
    14. consistency_score   — Inverse coefficient of variation (0-1)
    15. quizzes_attempted   — Total number of quizzes taken
    16. avg_score_all       — Average score across all quizzes
"""

import json
import statistics
from typing import Any, Optional


class PerformanceFeatureExtractor:
    """
    Extract performance features from a list of QuizResult objects.

    Produces a feature vector suitable for the Exam Performance
    Prediction model (GradientBoostingRegressor).

    Usage:
        extractor = PerformanceFeatureExtractor()
        features = extractor.extract(quiz_results_list)
    """

    # ── Main extraction ───────────────────────────────────────────

    def extract(self, quiz_results: list) -> dict:
        """
        Extract all 16 features from a user's quiz history.

        Parameters
        ----------
        quiz_results : list
            List of QuizResult model instances, ordered by date ascending.

        Returns
        -------
        dict with all 16 feature keys + metadata.
        """
        if not quiz_results:
            return self._empty_features()

        # Sort by attempt date ascending
        sorted_results = sorted(
            quiz_results,
            key=lambda r: getattr(r, "attempted_at", None) or 0,
        )

        latest = sorted_results[-1]
        total = len(sorted_results)

        # 1-6: Latest quiz features
        score = getattr(latest, "score", 0) or 0
        total_q = getattr(latest, "total_questions", 0) or 0
        percentage = getattr(latest, "percentage", 0) or 0
        accuracy = percentage / 100.0
        correct = score
        wrong = total_q - score

        # 7-8: Time features
        time_taken = getattr(latest, "time_taken", None) or 0
        avg_response = round(time_taken / max(total_q, 1), 2)

        # 9: Quiz difficulty (from answers JSON)
        quiz_difficulty = self._estimate_quiz_difficulty(
            getattr(latest, "answers", None)
        )

        # 10-11: Weak/strong topics from all results
        weak_count, strong_count = self._count_topic_strengths(sorted_results)

        # 12: Previous quiz scores (rolling avg of last 3 excluding latest)
        prev_scores = [
            getattr(r, "percentage", 0) or 0
            for r in sorted_results[:-1]
        ]
        prev_avg = statistics.mean(prev_scores[-3:]) if len(prev_scores) >= 1 else percentage

        # 13: Improvement trend (slope of last 5 scores)
        trend = self._compute_trend(sorted_results)

        # 14: Consistency score (inverse CV)
        all_scores = [
            getattr(r, "percentage", 0) or 0
            for r in sorted_results
        ]
        consistency = self._compute_consistency(all_scores)

        # 15-16: Overall stats
        avg_all = statistics.mean(all_scores) if all_scores else 0.0

        return {
            # Features for ML model (16 dimensions)
            "quiz_score": float(score),
            "percentage": float(percentage),
            "accuracy": float(accuracy),
            "total_questions": float(total_q),
            "correct_answers": float(correct),
            "wrong_answers": float(wrong),
            "avg_response_time": float(avg_response),
            "total_quiz_time": float(time_taken),
            "quiz_difficulty": float(quiz_difficulty),
            "weak_topics_count": float(weak_count),
            "strong_topics_count": float(strong_count),
            "previous_quiz_scores": float(prev_avg),
            "improvement_trend": float(trend),
            "consistency_score": float(consistency),
            "quizzes_attempted": float(total),
            "avg_score_all": float(avg_all),
            # Metadata (not used as features)
            "_total_quizzes": total,
            "_latest_id": getattr(latest, "id", None),
        }

    # ── Helper: estimate quiz difficulty ──────────────────────────

    def _estimate_quiz_difficulty(self, answers_json: Any) -> float:
        """
        Estimate average difficulty from answers data.
        0.0 = very easy, 1.0 = very hard.

        Uses heuristic: difficulty = (1 - accuracy across all users)
        For single-user estimate: based on answer distribution.
        """
        if not answers_json:
            return 0.5

        try:
            details = json.loads(answers_json) if isinstance(answers_json, str) else answers_json
        except (json.JSONDecodeError, TypeError):
            return 0.5

        if not isinstance(details, list) or not details:
            return 0.5

        # Estimate from how many questions the user got wrong
        # More wrong answers = harder quiz (from user's perspective)
        correct = sum(1 for d in details if d.get("is_correct", False))
        total = len(details)
        if total == 0:
            return 0.5

        # Invert: higher wrong ratio = higher difficulty
        return round(1.0 - (correct / total), 4)

    # ── Helper: topic strength analysis ───────────────────────────

    def _count_topic_strengths(
        self, sorted_results: list
    ) -> tuple[int, int]:
        """
        Count weak topics (appear in weak_areas) and strong topics (>80% avg).
        """
        weak_set = set()
        topic_scores: dict[str, list[float]] = {}

        for r in sorted_results:
            # Extract weak areas
            wa = getattr(r, "weak_areas", None)
            if wa:
                try:
                    areas = json.loads(wa) if isinstance(wa, str) else wa
                    if isinstance(areas, list):
                        for area in areas:
                            weak_set.add(str(area)[:80])
                except (json.JSONDecodeError, TypeError):
                    pass

            # Track per-topic scores
            topic = getattr(r, "topic", "Unknown") or "Unknown"
            pct = getattr(r, "percentage", 0) or 0
            if topic not in topic_scores:
                topic_scores[topic] = []
            topic_scores[topic].append(pct)

        # Strong topics = average > 80%
        strong_count = sum(
            1 for scores in topic_scores.values()
            if statistics.mean(scores) > 80
        )

        return len(weak_set), strong_count

    # ── Helper: improvement trend ─────────────────────────────────

    def _compute_trend(self, sorted_results: list) -> float:
        """
        Compute simple linear trend from last 5 quiz scores.
        Returns value from -1.0 (declining) to 1.0 (improving).
        """
        recent = [
            getattr(r, "percentage", 0) or 0
            for r in sorted_results[-5:]
        ]

        if len(recent) < 2:
            return 0.0

        # Simple slope: (last - first) / max_range
        max_range = max(recent) - min(recent) if max(recent) != min(recent) else 1
        slope = (recent[-1] - recent[0]) / max_range

        # Clamp to [-1, 1]
        return round(max(-1.0, min(1.0, slope)), 4)

    # ── Helper: consistency score ─────────────────────────────────

    def _compute_consistency(self, scores: list[float]) -> float:
        """
        Compute consistency as inverse coefficient of variation.
        0.0 = highly inconsistent, 1.0 = perfectly consistent.
        """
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
        # Invert and clamp: lower CV = higher consistency
        consistency = max(0.0, min(1.0, 1.0 - cv))
        return round(consistency, 4)

    # ── Empty features (fallback) ─────────────────────────────────

    def _empty_features(self) -> dict:
        """Return zeroed-out feature vector when no data exists."""
        return {
            "quiz_score": 0.0,
            "percentage": 0.0,
            "accuracy": 0.0,
            "total_questions": 0.0,
            "correct_answers": 0.0,
            "wrong_answers": 0.0,
            "avg_response_time": 0.0,
            "total_quiz_time": 0.0,
            "quiz_difficulty": 0.5,
            "weak_topics_count": 0.0,
            "strong_topics_count": 0.0,
            "previous_quiz_scores": 0.0,
            "improvement_trend": 0.0,
            "consistency_score": 0.0,
            "quizzes_attempted": 0.0,
            "avg_score_all": 0.0,
            "_total_quizzes": 0,
            "_latest_id": None,
        }

    # ── Feature vector for ML (order matters!) ────────────────────

    FEATURE_KEYS = [
        "quiz_score",
        "percentage",
        "accuracy",
        "total_questions",
        "correct_answers",
        "wrong_answers",
        "avg_response_time",
        "total_quiz_time",
        "quiz_difficulty",
        "weak_topics_count",
        "strong_topics_count",
        "previous_quiz_scores",
        "improvement_trend",
        "consistency_score",
        "quizzes_attempted",
        "avg_score_all",
    ]

    def to_vector(self, features: dict) -> list[float]:
        """
        Convert a features dict into a fixed-order list of 16 floats
        suitable for model input.
        """
        return [features.get(k, 0.0) for k in self.FEATURE_KEYS]