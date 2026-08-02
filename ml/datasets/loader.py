"""
ExamMate AI — Dataset Loader
==============================

Reusable dataset loading utilities for ML training pipelines.

Loads data from:
    - CSV files (ml/dataset.csv — legacy importance dataset)
    - Database models (QuizResult, GeneratedContent — for V2 models)
"""

import csv
import json
import os
from dataclasses import dataclass, field
from typing import Any, Optional

from ml.config.settings import LEGACY_DATASET_PATH, DATASETS_DIR


@dataclass
class Dataset:
    """
    Generic dataset container for ML pipelines.

    Attributes
    ----------
    texts : list[str]
        Input text features.
    labels : list[Any], optional
        Target labels (for supervised learning).
    metadata : dict
        Additional dataset info (size, class distribution, source).
    """
    texts: list[str] = field(default_factory=list)
    labels: list[Any] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)

    @property
    def size(self) -> int:
        return len(self.texts)

    @property
    def has_labels(self) -> bool:
        return len(self.labels) == len(self.texts) and len(self.labels) > 0

    @property
    def class_distribution(self) -> dict:
        """Return count of each unique label."""
        if not self.has_labels:
            return {}
        dist = {}
        for label in self.labels:
            dist[label] = dist.get(label, 0) + 1
        return dist

    def summary(self) -> str:
        """Return a human-readable summary string."""
        parts = [
            f"Dataset: {self.size} samples",
        ]
        if self.has_labels:
            parts.append(f"Labels: {dict(sorted(self.class_distribution.items()))}")
        if self.metadata:
            for k, v in self.metadata.items():
                parts.append(f"{k}: {v}")
        return " | ".join(parts)


# ── CSV-based dataset loaders ────────────────────────────────────

def load_importance_dataset(
    path: Optional[str] = None,
) -> Dataset:
    """
    Load the legacy importance training dataset.

    Parameters
    ----------
    path : str, optional
        Path to CSV file. Defaults to ml/dataset.csv.

    Returns
    -------
    Dataset with texts and importance labels (High/Medium/Low).
    """
    csv_path = path or LEGACY_DATASET_PATH

    if not os.path.exists(csv_path):
        return Dataset(
            texts=[],
            labels=[],
            metadata={"error": f"Dataset not found at {csv_path}", "source": csv_path},
        )

    texts: list[str] = []
    labels: list[str] = []

    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            text = row.get("text", "").strip()
            label = row.get("importance", "").strip()
            if text and label:
                texts.append(text)
                labels.append(label)

    return Dataset(
        texts=texts,
        labels=labels,
        metadata={
            "source": csv_path,
            "rows_loaded": len(texts),
            "class_distribution": dict(sorted(
                {k: labels.count(k) for k in set(labels)}.items()
            )),
        },
    )


# ── Database-based dataset loaders ───────────────────────────────

def load_quiz_results_dataset(quiz_results: list) -> Dataset:
    """
    Create a dataset from QuizResult model instances.

    Each quiz result is converted to a text entry (topic + weak areas)
    with the score as label.

    Parameters
    ----------
    quiz_results : list
        List of QuizResult model instances.

    Returns
    -------
    Dataset with synthetic text features and score labels.
    """
    texts: list[str] = []
    labels: list[Any] = []
    total_questions = 0
    total_correct = 0

    for result in quiz_results:
        # Combine topic + weak areas for text feature
        topic = getattr(result, "topic", "Unknown") or "Unknown"
        weak_areas = ""
        try:
            wa = getattr(result, "weak_areas", None)
            if wa:
                if isinstance(wa, str):
                    wa_parsed = json.loads(wa)
                else:
                    wa_parsed = wa
                if isinstance(wa_parsed, list):
                    weak_areas = " ".join(str(w) for w in wa_parsed)
        except (json.JSONDecodeError, TypeError):
            weak_areas = ""

        text = f"{topic} {weak_areas}".strip()
        if not text:
            text = f"Quiz result {getattr(result, 'id', 'unknown')}"

        texts.append(text)

        # Use percentage as label (0-100)
        pct = getattr(result, "percentage", 0) or 0
        labels.append(pct)

        total_questions += getattr(result, "total_questions", 0) or 0
        total_correct += getattr(result, "score", 0) or 0

    return Dataset(
        texts=texts,
        labels=labels,
        metadata={
            "source": "quiz_results",
            "total_questions_db": total_questions,
            "total_correct_db": total_correct,
            "avg_score": round(total_correct / max(total_questions, 1) * 100, 1),
        },
    )


def load_generated_mcqs_dataset(generated_contents: list) -> Dataset:
    """
    Create a dataset from GeneratedContent MCQs.

    Each MCQ becomes a text entry with its question text.

    Parameters
    ----------
    generated_contents : list
        List of GeneratedContent model instances with mcqs JSON.

    Returns
    -------
    Dataset with question texts (no labels — for unsupervised learning).
    """
    texts: list[str] = []
    mcq_count = 0

    for content in generated_contents:
        mcqs_json = getattr(content, "mcqs", None)
        if not mcqs_json:
            continue

        try:
            mcqs = json.loads(mcqs_json) if isinstance(mcqs_json, str) else mcqs_json
        except (json.JSONDecodeError, TypeError):
            continue

        if not isinstance(mcqs, list):
            continue

        for mcq in mcqs:
            question = mcq.get("question", "")
            if question.strip():
                texts.append(question.strip())
                mcq_count += 1

    return Dataset(
        texts=texts,
        labels=[],
        metadata={
            "source": "generated_content.mcqs",
            "total_mcqs": mcq_count,
            "contents_used": len(generated_contents),
        },
    )