from routes.analytics import analytics_bp
from routes.auth import auth_bp
from routes.dashboard import dashboard_bp
from routes.exam_predictor import exam_predictor_bp
from routes.gemini import gemini_bp
from routes.main import main_bp
from routes.ml import ml_bp
from routes.quiz import quiz_bp
from routes.study_buddy import study_buddy_bp
from routes.upload import upload_bp


def register_blueprints(app):
    """Register all application blueprints."""
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(upload_bp)
    app.register_blueprint(gemini_bp)
    app.register_blueprint(quiz_bp)
    app.register_blueprint(ml_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(study_buddy_bp)
    app.register_blueprint(exam_predictor_bp)
