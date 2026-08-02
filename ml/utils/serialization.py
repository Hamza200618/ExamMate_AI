"""
ExamMate AI — Model Serialization Utilities
==============================================

Reusable model save/load with versioning and registry support.

Stores each model in its own subdirectory under ml/models/:
    ml/models/
    ├── importance/          ← V1 legacy model
    │   ├── model.joblib
    │   ├── evaluation_metrics.json
    │   └── metadata.json
    ├── difficulty/          ← V2 model (future)
    │   ├── model.joblib
    │   └── metadata.json
    └── knowledge_tracing/   ← V2 model (future)
        ├── model.joblib
        └── metadata.json

Legacy V1 models are kept at their original paths for backward compatibility.
"""

import json
import os
from datetime import datetime
from typing import Any, Optional

import joblib

from ml.config.settings import MODELS_DIR, MODEL_REGISTRY


class ModelSerializer:
    """
    Save and load ML model artifacts with versioning.

    Each model gets its own subdirectory with versioned artifacts.

    Usage:
        serializer = ModelSerializer("difficulty")
        paths = serializer.save(pipeline, metrics)
        artifacts = serializer.load()
    """

    def __init__(self, model_name: str):
        """
        Parameters
        ----------
        model_name : str
            Unique model identifier (e.g., "importance", "difficulty").
        """
        self.model_name = model_name
        self.model_dir = os.path.join(MODELS_DIR, model_name)
        os.makedirs(self.model_dir, exist_ok=True)

        self._pipeline_path = os.path.join(self.model_dir, "pipeline.joblib")
        self._metadata_path = os.path.join(self.model_dir, "metadata.json")

    # ── Save ──────────────────────────────────────────────────────

    def save(
        self,
        pipeline: Any,
        metrics: Optional[dict] = None,
    ) -> dict:
        """
        Save pipeline and metadata to disk.

        Parameters
        ----------
        pipeline : Any
            sklearn Pipeline or estimator to save.
        metrics : dict, optional
            Evaluation metrics to save alongside the model.

        Returns
        -------
        dict with paths to saved artifacts.
        """
        # Save pipeline
        joblib.dump(pipeline, self._pipeline_path)

        # Build metadata
        metadata = self._build_metadata(metrics)

        # Save metadata
        with open(self._metadata_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2)

        return {
            "model_name": self.model_name,
            "pipeline_path": self._pipeline_path,
            "metadata_path": self._metadata_path,
            "timestamp": metadata.get("saved_at"),
        }

    def _build_metadata(self, metrics: Optional[dict] = None) -> dict:
        """Build model metadata dict."""
        registry_info = MODEL_REGISTRY.get(self.model_name, {})
        return {
            "model_name": self.model_name,
            "model_type": registry_info.get("type", "unknown"),
            "version": registry_info.get("version", "1.0.0"),
            "saved_at": datetime.utcnow().isoformat(),
            "pipeline_file": os.path.basename(self._pipeline_path),
            "metrics": metrics or {},
            "registry_info": registry_info,
        }

    # ── Load ──────────────────────────────────────────────────────

    def load(self) -> dict:
        """
        Load pipeline and metadata from disk.

        Returns
        -------
        dict with keys: pipeline, metadata, metrics.

        Raises
        ------
        FileNotFoundError
            If the model artifacts don't exist.
        """
        if not os.path.exists(self._pipeline_path):
            raise FileNotFoundError(
                f"Pipeline not found at {self._pipeline_path}. "
                f"Train the '{self.model_name}' model first."
            )

        pipeline = joblib.load(self._pipeline_path)
        metadata = {}
        metrics = {}

        if os.path.exists(self._metadata_path):
            with open(self._metadata_path, "r", encoding="utf-8") as f:
                metadata = json.load(f)
            metrics = metadata.get("metrics", {})

        return {
            "pipeline": pipeline,
            "metadata": metadata,
            "metrics": metrics,
        }

    # ── Metadata only ─────────────────────────────────────────────

    def get_metadata(self) -> dict:
        """Load only the metadata JSON (without loading the pipeline)."""
        if not os.path.exists(self._metadata_path):
            return {}
        with open(self._metadata_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def get_metrics(self) -> dict:
        """Load only the evaluation metrics."""
        metadata = self.get_metadata()
        return metadata.get("metrics", {})

    # ── Utility ───────────────────────────────────────────────────

    @property
    def exists(self) -> bool:
        """Check if a trained model exists on disk."""
        return os.path.exists(self._pipeline_path)

    def get_model_info(self) -> dict:
        """
        Get a summary of the saved model.

        Returns
        -------
        dict with model_name, exists, saved_at, metrics_summary.
        """
        metadata = self.get_metadata()
        return {
            "model_name": self.model_name,
            "exists": self.exists,
            "saved_at": metadata.get("saved_at", "never"),
            "version": metadata.get("version", "unknown"),
            "metrics_count": len(metadata.get("metrics", {})),
            "model_dir": self.model_dir,
        }

    def delete(self) -> bool:
        """
        Delete saved model artifacts from disk.

        Returns
        -------
        True if deleted, False if not found.
        """
        if not self.exists:
            return False

        try:
            if os.path.exists(self._pipeline_path):
                os.remove(self._pipeline_path)
            if os.path.exists(self._metadata_path):
                os.remove(self._metadata_path)
            return True
        except OSError:
            return False