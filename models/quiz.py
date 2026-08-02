"""
ExamMate AI — Quiz Result Model

Stores completed quiz attempts with scores, topic, and weak areas
identified during the quiz session.
"""

from datetime import datetime

from models import db


class QuizResult(db.Model):
    __tablename__ = "quiz_results"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False, index=True
    )
    content_id = db.Column(
        db.Integer, db.ForeignKey("generated_content.id"), nullable=True, index=True
    )
    topic = db.Column(db.String(255), nullable=False, default="Untitled Quiz")
    score = db.Column(db.Integer, nullable=False, default=0)
    total_questions = db.Column(db.Integer, nullable=False, default=0)
    answers = db.Column(db.Text, nullable=True)  # JSON: user's answers + correct answers
    weak_areas = db.Column(db.Text, nullable=True)  # JSON: topics the user got wrong
    time_taken = db.Column(db.Integer, nullable=True)  # seconds
    attempted_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    user = db.relationship("User", backref=db.backref("quiz_results", lazy="dynamic"))
    content = db.relationship("GeneratedContent", backref=db.backref("quiz_results", lazy="dynamic"))

    def __repr__(self):
        return f"<QuizResult {self.topic} score={self.score}/{self.total_questions}>"

    @property
    def percentage(self) -> float:
        if self.total_questions == 0:
            return 0.0
        return round((self.score / self.total_questions) * 100, 1)

    @property
    def passed(self) -> bool:
        return self.percentage >= 50.0