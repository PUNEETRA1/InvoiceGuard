
"""Flask application factory for InvoiceGuard backend."""

import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from sqlalchemy import event
from sqlalchemy.engine import Engine

from config import CONFIG_MAP
from .models import db
from .routes import register_blueprints
from .routes.auth import REVOKED_JTIS

load_dotenv()

jwt = JWTManager()


@event.listens_for(Engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record):
    """Enable foreign key enforcement on SQLite connections."""
    try:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
    except Exception:
        pass


def _ensure_directories(app: Flask) -> None:
    upload_dir = Path(app.config["UPLOAD_FOLDER"])
    upload_dir.mkdir(parents=True, exist_ok=True)

    uri = app.config.get("SQLALCHEMY_DATABASE_URI", "")

    if uri.startswith("sqlite:///"):
        db_path_str = uri.replace("sqlite:///", "", 1)

        if db_path_str and db_path_str != ":memory:":
            Path(db_path_str).parent.mkdir(
                parents=True,
                exist_ok=True
            )


def _register_jwt_callbacks(app: Flask) -> None:

    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header, jwt_payload):
        return jwt_payload.get("jti") in REVOKED_JTIS

    @jwt.unauthorized_loader
    def missing_token(reason):
        return jsonify({
            "error": "Authentication token is missing.",
            "details": reason
        }), 401

    @jwt.invalid_token_loader
    def invalid_token(reason):
        return jsonify({
            "error": "Invalid authentication token.",
            "details": reason
        }), 401

    @jwt.expired_token_loader
    def expired_token(jwt_header, jwt_payload):
        return jsonify({
            "error": "Session expired. Please log in again."
        }), 401

    @jwt.revoked_token_loader
    def revoked_token(jwt_header, jwt_payload):
        return jsonify({
            "error": "Session has been logged out. Please log in again."
        }), 401


def _register_error_handlers(app: Flask) -> None:

    @app.errorhandler(400)
    def bad_request(error):
        return jsonify({"error": "Bad request."}), 400

    @app.errorhandler(404)
    def not_found(error):
        return jsonify({
            "error": "Resource not found."
        }), 404

    @app.errorhandler(405)
    def method_not_allowed(error):
        return jsonify({
            "error": "HTTP method not allowed."
        }), 405

    @app.errorhandler(413)
    def file_too_large(error):
        max_mb = app.config.get(
            "MAX_CONTENT_LENGTH",
            5 * 1024 * 1024
        ) // (1024 * 1024)

        return jsonify({
            "error": f"Uploaded file exceeds the maximum size limit of {max_mb} MB."
        }), 413

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()

        return jsonify({
            "error": "An unexpected server error occurred."
        }), 500


def _register_cli(app: Flask) -> None:

    @app.cli.command("init-db")
    def init_db_command():
        """Initialize database tables."""

        with app.app_context():
            db.create_all()

        print("InvoiceGuard database tables initialized.")

    @app.cli.command("seed-demo")
    def seed_demo_command():
        """Populate development demo data."""

        from seed_demo import seed_demo_data

        if (
            app.config.get("ENV") == "production"
            or os.environ.get("FLASK_ENV") == "production"
        ):
            print(
                "Refusing to seed demo accounts in production environment."
            )
            return

        with app.app_context():
            db.create_all()

            created = seed_demo_data()

            if created:
                print("Demo data initialized successfully.")
            else:
                print("Demo data already exists; skipped seeding.")


def create_app(
    config_name: str | None = None,
    config_override: dict | None = None
) -> Flask:

    env_name = (
        config_name
        or os.environ.get("FLASK_ENV", "development")
    ).lower()

    config_class = CONFIG_MAP.get(
        env_name,
        CONFIG_MAP["development"]
    )

    app = Flask(__name__)

    app.config.from_object(config_class)

    if config_override:
        app.config.update(config_override)

    _ensure_directories(app)

    db.init_app(app)

    jwt.init_app(app)

    CORS(
        app,
        resources={
            r"/api/*": {
                "origins": app.config["CORS_ORIGINS"]
            }
        },
        supports_credentials=False,
        allow_headers=[
            "Content-Type",
            "Authorization"
        ],
        methods=[
            "GET",
            "POST",
            "PUT",
            "PATCH",
            "DELETE",
            "OPTIONS"
        ],
    )

    _register_jwt_callbacks(app)
    _register_error_handlers(app)

    register_blueprints(app)

    _register_cli(app)

    # Database initialization is performed separately.
    # Never call db.create_all() here.

    return app
