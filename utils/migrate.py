"""
ExamMate AI — Minimal schema migration utility.

Adds columns that were introduced after the initial ``db.create_all()``
call without requiring Alembic.

.. caution::
    This is a temporary measure for development. For production,
    switch to Alembic / Flask-Migrate.
"""

from sqlalchemy import inspect, text


def _column_exists(table_name: str, column_name: str, inspector) -> bool:
    """Return True if *column_name* already exists in *table_name*."""
    existing = {c["name"] for c in inspector.get_columns(table_name)}
    return column_name in existing


def run_migrations(engine) -> list[str]:
    """
    Check for known schema gaps and apply ALTER TABLE statements.
    Returns a list of human-readable messages describing what was done.
    """
    messages: list[str] = []
    inspector = inspect(engine)

    # ── uploads.cleaned_text (added in Phase 5) ──────────────────────
    if not _column_exists("uploads", "cleaned_text", inspector):
        stmt = text(
            "ALTER TABLE uploads "
            "ADD COLUMN cleaned_text LONGTEXT NULL AFTER extracted_text"
        )
        with engine.begin() as conn:
            conn.execute(stmt)
        messages.append("Added column uploads.cleaned_text")

    # ── quiz_results columns (added in Phase 7) ──────────────────────
    if _column_exists("quiz_results", "id", inspector):
        if not _column_exists("quiz_results", "content_id", inspector):
            stmt = text(
                "ALTER TABLE quiz_results "
                "ADD COLUMN content_id INT NULL AFTER user_id, "
                "ADD INDEX ix_quiz_results_content_id (content_id)"
            )
            with engine.begin() as conn:
                conn.execute(stmt)
            messages.append("Added column quiz_results.content_id")

        if not _column_exists("quiz_results", "total_questions", inspector):
            stmt = text(
                "ALTER TABLE quiz_results "
                "ADD COLUMN total_questions INT NOT NULL DEFAULT 0 AFTER score"
            )
            with engine.begin() as conn:
                conn.execute(stmt)
            messages.append("Added column quiz_results.total_questions")

        if not _column_exists("quiz_results", "answers", inspector):
            stmt = text(
                "ALTER TABLE quiz_results "
                "ADD COLUMN answers TEXT NULL AFTER weak_areas"
            )
            with engine.begin() as conn:
                conn.execute(stmt)
            messages.append("Added column quiz_results.answers")

        if not _column_exists("quiz_results", "time_taken", inspector):
            stmt = text(
                "ALTER TABLE quiz_results "
                "ADD COLUMN time_taken INT NULL AFTER answers"
            )
            with engine.begin() as conn:
                conn.execute(stmt)
            messages.append("Added column quiz_results.time_taken")

    return messages
