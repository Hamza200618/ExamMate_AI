"""
ExamMate AI — Study Buddy Chat Model
=======================================

Persists chat messages so conversation history survives page refreshes.
"""

from datetime import datetime

from models import db


class ChatMessage(db.Model):
    __tablename__ = "chat_messages"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False, index=True
    )
    upload_id = db.Column(db.Integer, nullable=True)
    upload_name = db.Column(db.String(255), nullable=True)
    role = db.Column(db.String(20), nullable=False, default="user")  # "user" or "buddy"
    content = db.Column(db.Text, nullable=False)
    sources = db.Column(db.Text, nullable=True)  # JSON: source chunks used
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def __repr__(self):
        return f"<ChatMessage {self.role}:{self.content[:50]}>"