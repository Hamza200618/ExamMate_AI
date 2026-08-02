"""
ExamMate AI — Quiz Feature Extraction
=======================================

Extract features from quiz results for ML model training.

Produces numerical feature vectors from:
    - Answer correctness patterns
    - Response times
    - Question difficulty history
    - Topic-specific performance
"""

import json
from typing import Any, Optional


class QuizFeatureExtractor:
    """
    Extract features from quiz result data for ML models.

    Works with QuizResult.answers JSON and QuizResult model fields.

    Usage:
        extractor = QuizFeatureExtractor()
        features = extractor.extract_answer_features(answers_json)
        stats = extractor.compute_topic_mastery(quiz_results_list)
    """

    # ── Answer-level features ─────────────────────────────────────

    @staticmethod
    def extract_answer_features(answers_json: str | list) -> dict:
        """
        Extract features from a single quiz's answers JSON.

        Parameters
        ----------
        answers_json : str | list
            The answers JSON string or parsed list from QuizResult.answers.

        Returns
        -------
        dict with keys:
            total_questions, correct_count, incorrect_count,
            accuracy, consecutive_correct, consecutive_incorrect,
            first_half_score, second_half_score, score_dropoff
        """
        if isinstance(answers_json, str):
            try:
                details = json.loads(answers_json)
            except (json.JSONDecodeError, TypeError):
                details = []
        else:
            details = answers_json or []

        if not details or not isinstance(details, list):
            return {
                "total_questions": 0,
                "correct_count": 0,
                "incorrect_count": 0,
                "accuracy": 0.0,
                "consecutive_correct": 0,
                "consecutive_incorrect": 0,
                "first_half_score": 0.0,
                "second_half_score": 0.0,
                "score_dropoff": 0.0,
            }

        total = len(details)
        correct = sum(1 for d in details if d.get("is_correct", False))
        incorrect = total - correct
        accuracy = correct / total if total > 0 else 0.0

        # Consecutive streaks
        max_consec_correct = 0
        max_consec_incorrect = 0
        current_correct = 0
        current_incorrect = 0

        for d in details:
            if d.get("is_correct", False):
                current_correct += 1
                current_incorrect = 0
                max_consec_correct = max(max_consec_correct, current_correct)
            else:
                current_incorrect += 1
                current_correct = 0
                max_consec_incorrect = max(max_consec_incorrect, current_incorrect)

        # First half vs second half performance
        mid = total // 2
        first_half = details[:mid]
        second_half = details[mid:]

        first_correct = sum(1 for d in first_half if d.get("is_correct", False))
        second_correct = sum(1 for d in second_half if d.get("is_correct", False))

        first_score = first_correct / len(first_half) if first_half else 0.0
        second_score = second_correct / len(second_half) if second_half else 0.0

        return {
            "total_questions": total,
            "correct_count": correct,
            "incorrect_count": incorrect,
            "accuracy": round(accuracy, 4),
            "consecutive_correct": max_consec_correct,
            "consecutive_incorrect": max_consec_incorrect,
            "first_half_score": round(first_score, 4),
            "second_half_score": round(second_score, 4),
            "score_dropoff": round(first_score - second_score, 4),
        }

    # ── Topic mastery features ────────────────────────────────────

    @staticmethod
    def compute_topic_mastery(quiz_results: list) -> dict:
        """
        Compute per-topic mastery scores from a list of quiz results.

        Parameters
        ----------
        quiz_results : list
            List of QuizResult model instances (or dicts with topic, score, total_questions).

        Returns
        -------
        dict mapping topic -> { avg_score, attempts, last_score, trend }
        """
        topic_data: dict[str, list[float]] = {}

        for result in quiz_results:
            topic = getattr(result, "topic", None) or result.get("topic", "Unknown")
            score = getattr(result, "percentage", None) or result.get("percentage", 0)

            if topic not in topic_data:
                topic_data[topic] = []
            topic_data[topic].append(score)

        mastery = {}
        for topic, scores in topic_data.items():
            if not scores:
                continue
            mastery[topic] = {
                "avg_score": round(sum(scores) / len(scores), 1),
                "attempts": len(scores),
                "last_score": scores[-1],
                "trend": "improving" if len(scores) >= 2 and scores[-1] > scores[0] else
                         "declining" if len(scores) >= 2 and scores[-1] < scores[0] else
                         "stable",
            }

        return mastery

    # ── Difficulty-based features ─────────────────────────────────

    @staticmethod
    def compute_difficulty_performance(
        answers_json: str | list,
        difficulties: Optional[dict[int, float]] = None,
    ) -> dict:
        """
        Compute accuracy broken down by question difficulty.

        Parameters
        ----------
        answers_json : str | list
            Quiz answers data.
        difficulties : dict[int, float], optional
            Mapping of question index -> difficulty score (0-1).

        Returns
        -------
        dict with keys: easy_accuracy, medium_accuracy, hard_accuracy, overall
        """
        if isinstance(answers_json, str):
            try:
                details = json.loads(answers_json)
            except (json.JSONDecodeError, TypeError):
                details = []
        else:
            details = answers_json or []

        if not details:
            return {"easy_accuracy": 0, "medium_accuracy": 0, "hard_accuracy": 0, "overall": 0}

        # Bucket questions by difficulty
        easy_correct = easy_total = 0
        medium_correct = medium_total = 0
        hard_correct = hard_total = 0

        for idx, d in enumerate(details):
            diff = difficulties.get(idx, 0.5) if difficulties else 0.5
            is_correct = d.get("is_correct", False)

            if diff < 0.33:
                easy_total += 1
                if is_correct:
                    easy_correct += 1
            elif diff < 0.66:
                medium_total += 1
                if is_correct:
                    medium_correct += 1
            else:
                hard_total += 1
                if is_correct:
                    hard_correct += 1

        return {
            "easy_accuracy": round(easy_correct / easy_total, 4) if easy_total else 0.0,
            "medium_accuracy": round(medium_correct / medium_total, 4) if medium_total else 0.0,
            "hard_accuracy": round(hard_correct / hard_total, 4) if hard_total else 0.0,
            "overall": round(
                (easy_correct + medium_correct + hard_correct) /
                max(easy_total + medium_total + hard_total, 1), 4
            ),
        }

    # ── Time-based features ───────────────────────────────────────

    @staticmethod
    def extract_time_features(time_taken: Optional[int], total_questions: int) -> dict:
        """
        Extract time management features from a quiz attempt.

        Parameters
        ----------
        time_taken : int or None
            Total seconds spent on the quiz.
        total_questions : int
            Number of questions in the quiz.

        Returns
        -------
        dict with: avg_time_per_question, was_rushed, was_paced
        """
        if time_taken is None or total_questions == 0:
            return {"avg_time_per_question": 0.0, "was_rushed": False, "was_paced": False}

        avg = time_taken / total_questions

        # Heuristic: <20s per question = rushed, 20-120s = paced, >120s = overthinking
        return {
            "avg_time_per_question": round(avg, 1),
            "was_rushed": avg < 20,
            "was_paced": 20 <= avg <= 120,
        }