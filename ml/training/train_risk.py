"""
ExamMate AI — Student Risk Prediction Training
=================================================

Trains a RandomForestClassifier to predict student risk level
(Low, Medium, High) from quiz performance features.

Target: risk_level (0=Low, 1=Medium, 2=High)

Uses the V2 infrastructure:
    - BaseTrainer for training pipeline
    - RiskFeatureExtractor for feature engineering
"""

import json
import os
import sys
from typing import Optional

# ── Ensure project root is on sys.path BEFORE any ml imports ─────
_project_root = None
for _p in [
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    os.getcwd(),
]:
    if os.path.exists(os.path.join(_p, "ml", "__init__.py")):
        _project_root = _p
        break
if _project_root is None:
    _p = os.path.dirname(os.path.abspath(__file__))
    for _ in range(5):
        if os.path.exists(os.path.join(_p, "ml", "__init__.py")):
            _project_root = _p
            break
        _p = os.path.dirname(_p)
if _project_root and _project_root not in sys.path:
    sys.path.insert(0, _project_root)
# ───────────────────────────────────────────────────────────────────

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ml.config.settings import MODEL_REGISTRY
from ml.datasets.loader import Dataset
from ml.training.base import BaseTrainer
from ml.features.risk_features import RiskFeatureExtractor


class RiskTrainer(BaseTrainer):
    """
    Trainer for the Student Risk Prediction model.

    Targets:
        - risk_level: 0 (Low), 1 (Medium), 2 (High)

    Algorithm: RandomForestClassifier with StandardScaler

    Usage:
        trainer = RiskTrainer()
        metrics = trainer.train(dataset)
        trainer.save()
    """

    def __init__(self, **kwargs):
        super().__init__(
            model_name="risk",
            **kwargs,
        )
        self._extractor = RiskFeatureExtractor()

    def _build_pipeline(self) -> Pipeline:
        """
        RandomForest for risk classification:
        - Handles mixed feature types well
        - Provides feature importance for interpretability
        - Robust to class imbalance
        """
        return Pipeline([
            ("scaler", StandardScaler()),
            ("classifier", RandomForestClassifier(
                n_estimators=200,
                max_depth=6,
                min_samples_leaf=3,
                class_weight="balanced",
                random_state=self.random_state,
            )),
        ])

    def _extract_features(
        self, dataset: Dataset
    ) -> tuple[np.ndarray, np.ndarray]:
        X_list = []
        y_list = []

        for i in range(dataset.size):
            text = dataset.texts[i]
            label = dataset.labels[i]

            try:
                quiz_data = json.loads(text) if isinstance(text, str) else text
            except (json.JSONDecodeError, TypeError):
                continue

            if not isinstance(quiz_data, list) or len(quiz_data) == 0:
                continue

            class QuizProxy:
                def __init__(self, data):
                    for k, v in data.items():
                        object.__setattr__(self, k, v)

            proxy_results = [QuizProxy(q) for q in quiz_data]
            features = self._extractor.extract(proxy_results)

            if features["_total_quizzes"] == 0:
                continue

            X_list.append(self._extractor.to_vector(features))
            y_list.append(int(label))

        if len(X_list) < 10:
            raise ValueError(
                f"Only {len(X_list)} valid training samples. Need at least 10."
            )

        return np.array(X_list), np.array(y_list)

    @staticmethod
    def risk_level_to_label(level: int) -> str:
        mapping = {0: "Low", 1: "Medium", 2: "High"}
        return mapping.get(level, "Unknown")

    @staticmethod
    def generate_recommendation(level: str, features: dict) -> str:
        """Generate a readable recommendation based on risk level and features."""
        if level == "Low":
            return "Keep up the great work! Maintain your study routine and challenge yourself with advanced topics."
        elif level == "High":
            parts = []
            if features.get("weak_topics", 0) > 3:
                parts.append("Revise weak topics identified in your quiz history.")
            if features.get("study_frequency", 1) < 1:
                parts.append("Practice more quizzes to build consistency.")
            if features.get("avg_quiz_score", 100) < 50:
                parts.append("Review core concepts before attempting new quizzes.")
            if not parts:
                parts.append("Focus on regular study habits and retake quizzes on weak areas.")
            return " ".join(parts)
        else:
            # Medium risk
            parts = []
            if features.get("weak_topics", 0) > 2:
                parts.append("Target your weak areas with focused practice.")
            if features.get("study_frequency", 1) < 2:
                parts.append("Increase quiz frequency to build momentum.")
            if not parts:
                parts.append("Keep practicing to move from Medium to Low risk.")
            return " ".join(parts)


def train_risk_model() -> dict:
    """Standalone entry point: train the risk prediction model."""
    print("=" * 55)
    print("  ExamMate AI — Student Risk Model Training")
    print("=" * 55)

    import random
    random.seed(42)
    np.random.seed(42)

    samples = []
    labels = []

    # Generate synthetic training data
    for risk_level in range(3):
        for _ in range(150):
            if risk_level == 0:       # Low risk
                readiness = random.uniform(65, 100)
                consistency = random.uniform(0.6, 1.0)
                weak = int(random.uniform(0, 3))
                avg_score = random.uniform(65, 100)
                frequency = random.uniform(2, 7)
                missed = int(random.uniform(0, 2))
                response_time = random.uniform(30, 90)
            elif risk_level == 1:      # Medium risk
                readiness = random.uniform(35, 70)
                consistency = random.uniform(0.3, 0.7)
                weak = int(random.uniform(2, 6))
                avg_score = random.uniform(35, 70)
                frequency = random.uniform(0.5, 3)
                missed = int(random.uniform(1, 5))
                response_time = random.uniform(20, 120)
            else:                       # High risk
                readiness = random.uniform(0, 40)
                consistency = random.uniform(0.0, 0.4)
                weak = int(random.uniform(4, 12))
                avg_score = random.uniform(0, 40)
                frequency = random.uniform(0, 1.5)
                missed = int(random.uniform(3, 15))
                response_time = random.uniform(10, 180)

            quiz_data = [{
                "percentage": avg_score,
                "time_taken": int(response_time * 10),
                "total_questions": 10,
                "score": int(avg_score / 100 * 10),
                "topic": f"Topic {random.randint(1, 5)}",
                "weak_areas": json.dumps([f"Weak area {j}" for j in range(weak)]) if weak > 0 else None,
            } for _ in range(max(1, int(frequency * 2)))]
            quiz_data[-1]["attempted_at"] = "2026-07-22T12:00:00"

            samples.append(json.dumps(quiz_data))
            labels.append(risk_level)

    dataset = Dataset(
        texts=samples,
        labels=labels,
        metadata={"source": "synthetic", "samples": len(samples)},
    )

    print(f"\n[INFO] Generated {dataset.size} training samples")
    print(f"[INFO] Class distribution: {dataset.class_distribution}")

    trainer = RiskTrainer(cv_folds=5)
    metrics = trainer.train(dataset, use_cv=True)

    print(f"\n[INFO] Training time: {metrics.get('training_time_seconds', 0):.2f}s")
    print(f"[INFO] Accuracy: {metrics.get('accuracy', 0):.2%}")
    if "cv_scores" in metrics and "mean" in metrics["cv_scores"]:
        print(f"[INFO] CV accuracy: {metrics['cv_scores']['mean']:.2%}")

    paths = trainer.save()
    print(f"\n[INFO] Model saved to: {paths['pipeline_path']}")

    MODEL_REGISTRY["risk"] = {
        "name": "Student Risk Predictor",
        "version": "2.0.0",
        "type": "classifier",
        "classes": ["Low", "Medium", "High"],
        "algorithm": "RandomForestClassifier",
        "features": 7,
        "legacy": False,
    }

    print(f"\n{'='*55}")
    print("  Training complete!")
    print(f"{'='*55}")

    return metrics


if __name__ == "__main__":
    train_risk_model()