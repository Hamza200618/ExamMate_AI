from flask import flash, redirect, url_for
from flask_login import LoginManager

login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message = "Please sign in to access this page."
login_manager.login_message_category = "warning"


@login_manager.user_loader
def load_user(user_id):
    from models import db
    from models.user import User

    return db.session.get(User, int(user_id))


def init_login_manager(app):
    login_manager.init_app(app)

    @login_manager.unauthorized_handler
    def unauthorized():
        flash("Please sign in to continue.", "warning")
        return redirect(url_for("auth.login"))
