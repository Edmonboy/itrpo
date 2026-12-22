from flask import Flask, abort, request, session, render_template
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from dotenv import load_dotenv
from sqlalchemy.exc import IntegrityError
import os
import secrets

load_dotenv()
db = SQLAlchemy()
login_manager = LoginManager()
migrate = Migrate()
login_manager.login_view = "auth.login"
login_manager.login_message = "Войдите, чтобы открыть этот раздел."


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.getenv("SECRET_KEY", "dev-only-change-me"),
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", "sqlite:///taskflow.db"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
    )
    if test_config:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)
    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)

    from app.models import User, Project, Task, Comment  # noqa: F401
    from app.auth import auth_bp
    from app.main import main_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)

    @app.errorhandler(IntegrityError)
    def handle_integrity_error(error):
        db.session.rollback()
        return render_template("error.html", message="Операция нарушает целостность данных."), 409

    @app.context_processor
    def csrf_helpers():
        def csrf_token():
            token = session.get("csrf_token")
            if not token:
                token = secrets.token_urlsafe(32)
                session["csrf_token"] = token
            return token
        return {"csrf_token": csrf_token}

    @app.before_request
    def protect_state_changes():
        if request.method == "POST" and not app.testing:
            expected = session.get("csrf_token")
            supplied = request.form.get("_csrf_token", "")
            if not expected or not secrets.compare_digest(expected, supplied):
                abort(400, description="Некорректный CSRF-токен")

    @app.context_processor
    def inject_helpers():
        from flask_login import current_user
        return {"current_user": current_user}

    return app
