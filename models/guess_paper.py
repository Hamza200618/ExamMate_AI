"""
ExamMate AI — Guess Paper Result Model
=========================================

Persists Guess Paper analysis results so generated reports
survive page refreshes and navigation.
"""

from datetime import datetime

from models import db


class GuessPaperResult(db.Model):
    __tablename__ = "guess_paper_results"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False, index=True
    )
    lecture_ids = db.Column(db.Text, nullable=True)   # JSON list of upload IDs
    past_paper_ids = db.Column(db.Text, nullable=True) # JSON list of upload IDs
    report_data = db.Column(db.Text, nullable=False)   # JSON: full analysis report
    lecture_course = db.Column(db.String(255), nullable=True)
    paper_course = db.Column(db.String(255), nullable=True)
    detected_course = db.Column(db.String(255), nullable=True)
    confidence = db.Column(db.Float, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def __repr__(self):
        return f"<GuessPaperResult {self.detected_course} conf={self.confidence}>"