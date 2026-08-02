"""
ExamMate AI — Exam Performance Prediction Training
=====================================================

Trains a GradientBoostingRegressor to predict exam readiness from
quiz performance features.

Target: readiness_score (0-100) derived from historical quiz data.

Uses the V2 infrastructure:
    - BaseTrainer for training pipeline
    - PerformanceFeatureExtractor for feature engineering
    - Dataset loader for data ingestion
"""

import json
import os
import sys
from typing import Optional

# Ensure the project root is on sys.path so 'ml' package is importable
# Tries multiple strategies to find the project root
_project_root = None
for _p in [
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    os.path.dirname(os.path.dirname(os.path.abspath("."))),
    os.getcwd(),
]:
    _candidate = _p
    if os.path.exists(os.path.join(_candidate, "ml", "__init__.py")):
        _project_root = _candidate
        break

if _project_root is None:
    # Fallback: search upwards from script location
    _p = os.path.dirname(os.path.abspath(__file__))
    for _ in range(5):
        if os.path.exists(os.path.join(_p, "ml", "__init__.py")):
            _project_root = _p
            break
        _p = os.path.dirname(_p)

if _project_root and _project_root not in sys.path:
    sys.path.insert(0, _project_root)

import numpy as np
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ml.config.settings import MODEL_REGISTRY
from ml.datasets.loader import Dataset
from ml.training.base import BaseTrainer
from ml.features.performance_features import PerformanceFeatureExtractor


class PerformanceTrainer(BaseTrainer):
    """
    Trainer for the Exam Performance Prediction model.

    Targets:
        - readiness_score (0-100): How prepared the student is

    Algorithm: GradientBoostingRegressor with StandardScaler

    Usage:
        trainer = PerformanceTrainer()
        metrics = trainer.train(dataset)
        trainer.save()
    """

    def __init__(self, **kwargs):
        super().__init__(
            model_name="performance",
            **kwargs,
        )
        self._extractor = PerformanceFeatureExtractor()

    # ── Build pipeline ────────────────────────────────────────────

    def _build_pipeline(self) -> Pipeline:
        """
        Build sklearn pipeline: StandardScaler → GradientBoostingRegressor.

        GradientBoosting is chosen because:
        1. Handles mixed feature scales without extensive tuning
        2. Captures non-linear relationships (e.g., diminishing returns)
        3. Provides feature importance for interpretability
        4. Robust to outliers in quiz data
        """
        return Pipeline([
            ("scaler", StandardScaler()),
            ("regressor", GradientBoostingRegressor(
                n_estimators=200,
                max_depth=4,
                learning_rate=0.1,
                min_samples_leaf=5,
                subsample=0.8,
                random_state=self.random_state,
                loss="huber",  # More robust to outliers than LS
            )),
        ])

    # ── Feature extraction ────────────────────────────────────────

    def _extract_features(
        self, dataset: Dataset
    ) -> tuple[np.ndarray, np.ndarray]:
        """
        Convert dataset into training features and targets.

        Each sample in the dataset is a dict with:
            - texts[i] = JSON string of quiz_results list
            - labels[i] = readiness_score (0-100)

        For training, we simulate by using quiz data features
        to predict the readiness score (which is computed from
        the same features as the target).
        """
        X_list = []
        y_list = []

        for i in range(dataset.size):
            text = dataset.texts[i]
            label = dataset.labels[i]

            # Parse the quiz results JSON from the text field
            try:
                quiz_data = json.loads(text) if isinstance(text, str) else text
            except (json.JSONDecodeError, TypeError):
                continue

            if not isinstance(quiz_data, list) or len(quiz_data) == 0:
                continue

            # Extract features from this user's quiz history
            # Convert dicts to simple objects with attribute access
            class QuizProxy:
                def __init__(self, data):
                    for k, v in data.items():
                        object.__setattr__(self, k, v)

            proxy_results = [QuizProxy(q) for q in quiz_data]
            features = self._extractor.extract(proxy_results)

            # Skip users with no quiz data
            if features["_total_quizzes"] == 0:
                continue

            # Feature vector
            X_list.append(self._extractor.to_vector(features))

            # Target: readiness score (0-100)
            y_list.append(float(label))

        if len(X_list) < 5:
            raise ValueError(
                f"Only {len(X_list)} valid training samples. "
                f"Need at least 5."
            )

        return np.array(X_list), np.array(y_list)

    # ── Override evaluate for regression ──────────────────────────

    def _evaluate(self, pipeline, X_test, y_test, X_train, y_train):
        """Override to add readiness-specific metrics."""
        metrics = super()._evaluate(pipeline, X_test, y_test, X_train, y_train)

        y_pred = pipeline.predict(X_test)

        # Grade classification accuracy
        grade_true = self._score_to_grade(y_test)
        grade_pred = self._score_to_grade(y_pred)
        grade_accuracy = np.mean(grade_true == grade_pred)
        metrics["grade_accuracy"] = round(float(grade_accuracy), 4)

        # Mean absolute error in percentage points
        from sklearn.metrics import mean_absolute_error
        mae = mean_absolute_error(y_test, y_pred)
        metrics["mae_points"] = round(float(mae), 2)

        return metrics

    # ── Grade conversion ──────────────────────────────────────────

    @staticmethod
    def _score_to_grade(scores: np.ndarray) -> list[str]:
        """Convert numeric scores to letter grades."""
        grades = []
        for s in scores:
            if s >= 90:
                grades.append("A+")
            elif s >= 80:
                grades.append("A")
            elif s >= 70:
                grades.append("B")
            elif s >= 60:
                grades.append("C")
            elif s >= 50:
                grades.append("D")
            else:
                grades.append("F")
        return grades

    @staticmethod
    def score_to_grade(score: float) -> str:
        """Convert a single numeric score to letter grade."""
        if score >= 90:
            return "A+"
        elif score >= 80:
            return "A"
        elif score >= 70:
            return "A-"
        elif score >= 60:
            return "B"
        elif score >= 50:
            return "C"
        else:
            return "F"


# ── Standalone training entry point ──────────────────────────────

def train_performance_model(output_dir: Optional[str] = None) -> dict:
    """
    Train the performance prediction model using synthetic training data
    generated from realistic quiz performance patterns.

    This function:
        1. Generates synthetic training samples covering the full range
           of quiz performance (10-100% readiness)
        2. Trains the GradientBoostingRegressor
        3. Saves model artifacts
        4. Returns evaluation metrics

    Parameters
    ----------
    output_dir : str, optional
        Custom output directory (defaults to ml/models/performance/).

    Returns
    -------
    dict of evaluation metrics.
    """
    print("=" * 55)
    print("  ExamMate AI — Performance Model Training")
    print("=" * 55)

    # Generate synthetic training data
    # This creates realistic quiz patterns mapped to readiness scores
    import random
    random.seed(42)
    np.random.seed(42)

    samples = []
    readiness_levels = []

    # Generate samples across the readiness spectrum
    for readiness in range(5, 100, 1):
        for _ in range(3):  # 3 variations per readiness level
            score = int(readiness * random.uniform(0.7, 1.0) / 100 * 15)
            total_q = 15
            pct = (score / total_q) * 100
            time_taken = total_q * random.randint(30, 90)
            weak = max(0, int((100 - readiness) / 15))
            strong = max(0, int(readiness / 20))

            quiz_data = [{
                "score": score,
                "total_questions": total_q,
                "percentage": pct,
                "time_taken": time_taken,
                "topic": f"Topic {i % 5 + 1}",
                "weak_areas": json.dumps([f"Weak area {j}" for j in range(weak)]) if weak > 0 else None,
                "answers": json.dumps([
                    {"is_correct": j < score}
                    for j in range(total_q)
                ]),
            } for i in range(max(1, int(readiness / 20) + 1))]

            samples.append(json.dumps(quiz_data))
            readiness_levels.append(float(readiness))

    dataset = Dataset(
        texts=samples,
        labels=readiness_levels,
        metadata={
            "source": "synthetic",
            "samples": len(samples),
            "readiness_range": f"{min(readiness_levels):.0f}-{max(readiness_levels):.0f}",
        },
    )

    print(f"\n[INFO] Generated {dataset.size} training samples")
    print(f"[INFO] Readiness range: {min(readiness_levels):.0f}% – {max(readiness_levels):.0f}%")

    # Train
    trainer = PerformanceTrainer(cv_folds=5)
    metrics = trainer.train(dataset, use_cv=True)

    print(f"\n[INFO] Training time: {metrics.get('training_time_seconds', 0):.2f}s")
    print(f"[INFO] R² score: {metrics.get('r2', 0):.4f}")
    print(f"[INFO] RMSE: {metrics.get('rmse', 0):.2f} points")
    if "grade_accuracy" in metrics:
        print(f"[INFO] Grade accuracy: {metrics['grade_accuracy']:.1%}")

    # Save
    paths = trainer.save()
    print(f"\n[INFO] Model saved to: {paths['pipeline_path']}")
    print(f"[INFO] Metadata saved to: {paths['metadata_path']}")

    # Update registry
    MODEL_REGISTRY["performance"] = {
        "name": "Exam Performance Predictor",
        "version": "2.0.0",
        "type": "regressor",
        "algorithm": "GradientBoostingRegressor",
        "features": 16,
        "legacy": False,
    }

    print(f"\n{'='*55}")
    print("  Training complete!")
    print(f"{'='*55}")

    return metrics


if __name__ == "__main__":
    train_performance_model()