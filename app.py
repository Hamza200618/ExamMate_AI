import json
import os

from flask import Flask, g, request
from flask_login import current_user
from flask_wtf import CSRFProtect

from config import config_by_name, default_config
from models.user import User, db  # noqa: F401 — register models with SQLAlchemy
from routes import register_blueprints
from utils import register_error_handlers
from utils.login_manager import init_login_manager
from utils.migrate import run_migrations
from utils.translator import translate_ui_label, translate_text, translate_ai_content

csrf = CSRFProtect()


def create_app(config_name=None):
    """Application factory for ExamMate AI."""
    if config_name is None:
        config_name = os.getenv("FLASK_CONFIG", default_config)

    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.config.from_object(config_by_name[config_name])

    db.init_app(app)
    csrf.init_app(app)
    init_login_manager(app)
    register_blueprints(app)
    register_error_handlers(app)

    @app.template_filter("from_json")
    def from_json_filter(value):
        """Deserialize a JSON string in Jinja2 templates."""
        if value is None:
            return None
        try:
            return json.loads(value)
        except (TypeError, ValueError):
            return value

    @app.context_processor
    def inject_globals():
        """Inject global variables and translation helpers into all templates."""
        from datetime import datetime

        lang = "English"
        if current_user.is_authenticated:
            lang = current_user.preferred_language

        return {
            "app_name": "ExamMate AI",
            "app_version": "2.0.0",
            "current_year": datetime.now().year,
            "flash_categories": app.config.get("FLASH_CATEGORIES", {}),
            "preferred_language": lang,
            "_": lambda label: translate_ui_label(label, lang),
        }

    with app.app_context():
        db.create_all()
        # Apply schema additions for columns added after initial deploy
        for msg in run_migrations(db.engine):
            app.logger.info("Migration: %s", msg)

    return app


app = create_app()


if __name__ == "__main__":
    app.run(
        host=os.getenv("FLASK_HOST", "127.0.0.1"),
        port=int(os.getenv("FLASK_PORT", "5000")),
        debug=app.config.get("DEBUG", True),
    )
