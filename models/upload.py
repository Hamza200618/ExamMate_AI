from datetime import datetime

from models import db


class Upload(db.Model):
    __tablename__ = "uploads"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    file_name = db.Column(db.String(255), nullable=False)
    extracted_text = db.Column(db.Text, nullable=True)
    cleaned_text = db.Column(db.Text, nullable=True)
    upload_date = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    user = db.relationship("User", backref=db.backref("uploads", lazy="dynamic"))

    def __repr__(self):
        return f"<Upload {self.file_name}>"

    def preview_text(self, max_length: int = 1500) -> str:
        """Return a truncated preview of the extracted text."""
        if not self.extracted_text:
            return ""
        text = self.extracted_text.strip()
        if len(text) <= max_length:
            return text
        return text[:max_length] + "…"

    @property
    def text_length(self) -> int:
        return len(self.extracted_text or "")
