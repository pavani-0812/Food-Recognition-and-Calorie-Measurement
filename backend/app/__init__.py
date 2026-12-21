import os
from flask import Flask, jsonify, send_from_directory
from sqlalchemy import text
from config import Config
from app.extensions import cors, db
from app.routes.auth import auth_bp
from app.routes.food import food_bp
from app.routes.nutrition import nutrition_bp


def _ensure_sqlite_schema() -> None:
    """Safely add newly introduced columns to an existing SQLite database."""
    migrations = {
        "password_reset_tokens": [
            ("otp_code", "VARCHAR(16)"),
        ],
        "meal_analyses": [
            ("dietary_preference", "VARCHAR(40) DEFAULT 'Other'"),
            ("servings", "FLOAT NOT NULL DEFAULT 1.0"),
            ("description", "TEXT"),
            ("images_json", "TEXT"),
        ],
        "meal_items": [
            ("source_image_index", "INTEGER NOT NULL DEFAULT 0"),
            ("source_image_name", "VARCHAR(255)"),
            ("source_image_path", "VARCHAR(500)"),
            ("source_annotated_path", "VARCHAR(500)"),
            ("servings", "FLOAT NOT NULL DEFAULT 1.0"),
        ],
    }

    for table_name, columns in migrations.items():
        rows = db.session.execute(text(f"PRAGMA table_info({table_name})")).fetchall()
        existing = {row[1] for row in rows}
        for col_name, col_def in columns:
            if col_name not in existing:
                db.session.execute(
                    text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_def}")
                )
    db.session.commit()


def create_app(config_class=Config) -> Flask:
    """Flask application factory for NutriVision."""
    flask_app = Flask(__name__)
    flask_app.config.from_object(config_class)

    os.makedirs(flask_app.config["INSTANCE_DIR"], exist_ok=True)
    os.makedirs(flask_app.config["UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(flask_app.config["CROPS_FOLDER"], exist_ok=True)
    os.makedirs(flask_app.config["ANNOTATED_FOLDER"], exist_ok=True)

    # Set Ultralytics config inside writable workspace instance directory
    os.environ.setdefault("YOLO_CONFIG_DIR", flask_app.config["INSTANCE_DIR"])

    db.init_app(flask_app)
    cors.init_app(flask_app, resources={r"/api/*": {"origins": "*"}, r"/uploads/*": {"origins": "*"}})

    flask_app.register_blueprint(auth_bp)
    flask_app.register_blueprint(food_bp)
    flask_app.register_blueprint(nutrition_bp)

    @flask_app.route("/uploads/<path:filename>", methods=["GET"])
    def serve_upload(filename: str):
        return send_from_directory(flask_app.config["UPLOAD_FOLDER"], filename)

    @flask_app.route("/api/health", methods=["GET"])
    def health():
        return jsonify({
            "status": "healthy",
            "service": "NutriVision AI API",
        }), 200

    with flask_app.app_context():
        from app import models as _models  # noqa: F401
        db.create_all()
        _ensure_sqlite_schema()

    return flask_app
