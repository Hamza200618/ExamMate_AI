from datetime import datetime

from models import db


class GeneratedContent(db.Model):
    __tablename__ = "generated_content"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False, index=True
    )
    upload_id = db.Column(
        db.Integer, db.ForeignKey("uploads.id"), nullable=False, index=True
    )
    summary = db.Column(db.Text, nullable=True)
    mcqs = db.Column(db.Text, nullable=True)
    questions = db.Column(db.Text, nullable=True)
    explanations = db.Column(db.Text, nullable=True)
    language = db.Column(db.String(50), nullable=False, default="English")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    user = db.relationship("User", backref=db.backref("generated", lazy="dynamic"))
    upload = db.relationship("Upload", backref=db.backref("generated", lazy="dynamic"))

    def __repr__(self):
        return f"<GeneratedContent upload={self.upload_id}>"