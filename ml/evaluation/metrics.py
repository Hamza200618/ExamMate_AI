"""
ExamMate AI — Model Evaluation Utilities
===========================================

Reusable evaluation metrics and reporting for ML models.

Provides:
    - Classification metrics (accuracy, precision, recall, F1)
    - Regression metrics (MSE, RMSE, MAE, R²)
    - Confusion matrix generation
    - Metric comparison across models
    - Human-readable report generation
"""

import json
from typing import Any, Optional

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)


class ModelEvaluator:
    """
    Evaluates ML model performance with standard metrics.

    Works with both classifiers and regressors.
    Generates human-readable and machine-parseable evaluation reports.

    Usage:
        evaluator = ModelEvaluator()
        results = evaluator.evaluate_classifier(y_true, y_pred, y_proba)
        report = evaluator.generate_report(results, "My Model")
    """

    # ── Classification evaluation ─────────────────────────────────

    @staticmethod
    def evaluate_classifier(
        y_true: np.ndarray,
        y_pred: np.ndarray,
        y_proba: Optional[np.ndarray] = None,
        class_names: Optional[list[str]] = None,
    ) -> dict:
        """
        Evaluate a classifier with comprehensive metrics.

        Parameters
        ----------
        y_true : np.ndarray
            Ground truth labels.
        y_pred : np.ndarray
            Predicted labels.
        y_proba : np.ndarray, optional
            Prediction probabilities (for AUC).
        class_names : list[str], optional
            Names of classes.

        Returns
        -------
        dict with accuracy, precision, recall, f1, confusion_matrix, etc.
        """
        metrics = {
            "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
            "precision_macro": round(float(precision_score(y_true, y_pred, average="macro", zero_division=0)), 4),
            "recall_macro": round(float(recall_score(y_true, y_pred, average="macro", zero_division=0)), 4),
            "f1_macro": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
            "f1_weighted": round(float(f1_score(y_true, y_pred, average="weighted", zero_division=0)), 4),
        }

        # Confusion matrix
        cm = confusion_matrix(y_true, y_pred)
        metrics["confusion_matrix"] = cm.tolist()

        # Per-class metrics
        report = classification_report(
            y_true, y_pred,
            target_names=class_names,
            output_dict=True,
            zero_division=0,
        )
        metrics["per_class"] = {}
        for cls_name, cls_metrics in report.items():
            if isinstance(cls_metrics, dict):
                metrics["per_class"][cls_name] = {
                    k: round(float(v), 4) if isinstance(v, float) else v
                    for k, v in cls_metrics.items()
                }

        # AUC (if probabilities available and binary)
        if y_proba is not None and y_proba.shape[1] == 2:
            try:
                metrics["auc_roc"] = round(
                    float(roc_auc_score(y_true, y_proba[:, 1])), 4
                )
            except Exception:
                pass

        # Sample counts
        metrics["total_samples"] = len(y_true)
        metrics["correct_predictions"] = int(np.sum(y_true == y_pred))
        metrics["incorrect_predictions"] = int(np.sum(y_true != y_pred))

        return metrics

    # ── Regression evaluation ─────────────────────────────────────

    @staticmethod
    def evaluate_regressor(
        y_true: np.ndarray,
        y_pred: np.ndarray,
    ) -> dict:
        """
        Evaluate a regressor with standard metrics.

        Parameters
        ----------
        y_true : np.ndarray
            Ground truth values.
        y_pred : np.ndarray
            Predicted values.

        Returns
        -------
        dict with mse, rmse, mae, r2, etc.
        """
        mse = mean_squared_error(y_true, y_pred)
        return {
            "mse": round(float(mse), 4),
            "rmse": round(float(np.sqrt(mse)), 4),
            "mae": round(float(mean_absolute_error(y_true, y_pred)), 4),
            "r2": round(float(r2_score(y_true, y_pred)), 4),
            "total_samples": len(y_true),
        }

    # ── Report generation ─────────────────────────────────────────

    @staticmethod
    def generate_report(metrics: dict, model_name: str = "Model") -> str:
        """
        Generate a human-readable evaluation report string.

        Parameters
        ----------
        metrics : dict
            Metrics dictionary from evaluate_classifier or evaluate_regressor.
        model_name : str
            Name of the model for the report header.

        Returns
        -------
        str
            Formatted report.
        """
        lines = [
            f"{'='*55}",
            f"  ExamMate AI — Model Evaluation Report",
            f"  Model: {model_name}",
            f"{'='*55}",
        ]

        # Classification report
        if "accuracy" in metrics:
            lines.extend([
                f"\n  Classification Metrics:",
                f"  Accuracy:  {metrics['accuracy']:.2%}",
                f"  Precision: {metrics['precision_macro']:.2%} (macro)",
                f"  Recall:    {metrics['recall_macro']:.2%} (macro)",
                f"  F1-Score:  {metrics['f1_macro']:.2%} (macro)",
            ])
            if "auc_roc" in metrics:
                lines.append(f"  AUC-ROC:   {metrics['auc_roc']:.2%}")

            lines.extend([
                f"\n  Predictions: {metrics['correct_predictions']}/{metrics['total_samples']} correct",
                f"              ({metrics['incorrect_predictions']} incorrect)",
            ])

            # Confusion matrix
            cm = metrics.get("confusion_matrix", [])
            if cm:
                lines.append(f"\n  Confusion Matrix:")
                for row in cm:
                    lines.append(f"    {row}")

            # Per-class breakdown
            per_class = metrics.get("per_class", {})
            if per_class:
                lines.append(f"\n  Per-Class Breakdown:")
                for cls_name, cls_m in per_class.items():
                    if isinstance(cls_m, dict):
                        lines.append(
                            f"    {cls_name:15s}  prec={cls_m.get('precision', 0):.2%}  "
                            f"rec={cls_m.get('recall', 0):.2%}  "
                            f"f1={cls_m.get('f1-score', 0):.2%}  "
                            f"support={cls_m.get('support', 0)}"
                        )

        # Regression report
        if "r2" in metrics:
            lines.extend([
                f"\n  Regression Metrics:",
                f"  R²:        {metrics['r2']:.4f}",
                f"  RMSE:      {metrics['rmse']:.4f}",
                f"  MAE:       {metrics['mae']:.4f}",
                f"  Samples:   {metrics['total_samples']}",
            ])

        lines.append(f"\n{'='*55}")
        return "\n".join(lines)

    # ── Cross-validation results ──────────────────────────────────

    @staticmethod
    def format_cv_results(cv_scores: dict) -> str:
        """
        Format cross-validation results into a readable string.

        Parameters
        ----------
        cv_scores : dict
            Dict with 'mean', 'std', 'folds' keys.

        Returns
        -------
        str
            Formatted CV results.
        """
        if "error" in cv_scores:
            return f"  CV Error: {cv_scores['error']}"

        mean = cv_scores.get("mean", 0)
        std = cv_scores.get("std", 0)
        folds = cv_scores.get("folds", [])

        lines = [
            f"  Cross-Validation ({len(folds)} folds):",
            f"    Mean: {mean:.2%}",
            f"    Std:  {std:.2%}",
        ]
        if folds:
            lines.append(f"    Per-fold: {[round(f, 4) for f in folds]}")
        return "\n".join(lines)

    # ── Compare multiple models ───────────────────────────────────

    @staticmethod
    def compare_models(models_metrics: dict[str, dict]) -> str:
        """
        Compare metrics across multiple models.

        Parameters
        ----------
        models_metrics : dict[str, dict]
            Mapping of model_name -> metrics dict.

        Returns
        -------
        str
            Comparison table as a string.
        """
        if not models_metrics:
            return "No models to compare."

        # Determine metric keys
        all_keys = set()
        for metrics in models_metrics.values():
            all_keys.update(metrics.keys())

        # Filter to common scalar metrics
        scalar_keys = [
            k for k in sorted(all_keys)
            if isinstance(list(models_metrics.values())[0].get(k), (int, float))
        ]

        lines = [
            f"{'='*60}",
            f"  Model Comparison",
            f"{'='*60}",
        ]

        # Header
        header = f"  {'Metric':20s}" + "".join(
            f"  {name:15s}" for name in models_metrics.keys()
        )
        lines.append(header)
        lines.append(f"  {'-'*20}" + "".join(
            f"  {'-'*15}" for _ in models_metrics.keys()
        ))

        # Rows
        for key in scalar_keys:
            row = f"  {key:20s}"
            for metrics in models_metrics.values():
                val = metrics.get(key, "")
                if isinstance(val, float):
                    row += f"  {val:<15.4f}"
                else:
                    row += f"  {str(val):<15s}"
            lines.append(row)

        lines.append(f"{'='*60}")
        return "\n".join(lines)