from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

from models.generated import GeneratedContent  # noqa: E402, F401
from models.quiz import QuizResult  # noqa: E402, F401
from models.upload import Upload  # noqa: E402, F401
from models.user import User  # noqa: E402, F401
from models.study_buddy import ChatMessage  # noqa: E402, F401
from models.guess_paper import GuessPaperResult  # noqa: E402, F401

__all__ = ["db", "User", "Upload", "GeneratedContent", "QuizResult", "ChatMessage", "GuessPaperResult"]
