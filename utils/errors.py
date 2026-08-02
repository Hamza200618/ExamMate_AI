"""
ExamMate AI — Global Error Handlers

Provides polished, branded error pages and API error responses
for production-ready UX.
"""

from flask import flash, redirect, render_template, request, url_for


def register_error_handlers(app):
    """Register global HTTP error handlers with branded responses."""

    @app.errorhandler(404)
    def not_found(error):
        if request.path.startswith("/api/"):
            return {"error": "Resource not found", "status": 404}, 404
        return (
            render_template(
                "errors/404.html",
                page_title="Page Not Found",
                error_code=404,
                error_message="The page you're looking for doesn't exist or has been moved.",
            ),
            404,
        )

    @app.errorhandler(500)
    def internal_error(error):
        from models import db

        db.session.rollback()
        app.logger.exception("Internal server error: %s", error)
        if request.path.startswith("/api/"):
            return {"error": "Internal server error", "status": 500}, 500
        return (
            render_template(
                "errors/500.html",
                page_title="Server Error",
                error_code=500,
                error_message="Something went wrong on our end. Our team has been notified.",
            ),
            500,
        )

    @app.errorhandler(403)
    def forbidden(error):
        if request.path.startswith("/api/"):
            return {"error": "Forbidden", "status": 403}, 403
        flash("You do not have permission to access that resource.", "error")
        return redirect(url_for("main.index"))

    @app.errorhandler(413)
    def request_entity_too_large(error):
        max_mb = app.config.get("MAX_CONTENT_LENGTH", 0) // (1024 * 1024)
        flash(f"File too large. Maximum upload size is {max_mb} MB.", "error")
        if request.path.startswith("/upload") or request.endpoint == "upload.index":
            return redirect(url_for("upload.index"))
        return redirect(url_for("main.index"))

    @app.errorhandler(401)
    def unauthorized(error):
        if request.path.startswith("/api/"):
            return {"error": "Unauthorized", "status": 401}, 401
        flash("Please sign in to access this page.", "warning")
        return redirect(url_for("auth.login"))

    @app.errorhandler(429)
    def rate_limit_exceeded(error):
        flash("Too many requests. Please slow down and try again.", "warning")
        return redirect(url_for("main.index"))