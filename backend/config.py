import os
from datetime import timedelta

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(BASE_DIR, ".."))


class Config:
    """Application configuration for NutriVision backend."""

    SECRET_KEY = os.environ.get("NUTRIVISION_SECRET_KEY", "nutrivision-dev-secret-change-in-production")
    JWT_SECRET_KEY = os.environ.get("NUTRIVISION_JWT_SECRET", "nutrivision-jwt-secret-change-in-production")
    JWT_EXPIRATION_DELTA = timedelta(days=7)
    JWT_REMEMBER_EXPIRATION_DELTA = timedelta(days=30)

    INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
    CROPS_FOLDER = os.path.join(UPLOAD_FOLDER, "crops")
    ANNOTATED_FOLDER = os.path.join(UPLOAD_FOLDER, "annotated")

    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{os.path.join(INSTANCE_DIR, 'nutrivision.db')}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB upload limit
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "bmp"}

    # Model paths
    MODELS_DIR = os.path.join(PROJECT_ROOT, "models")
    FOOD_DETECTOR_MODEL = os.path.join(MODELS_DIR, "food_detector", "yolov8_indian_food.pt")
    GENERAL_FOOD_DETECTOR_MODEL = os.path.join(MODELS_DIR, "food_detector", "yolov8s-worldv2.pt")
    FOOD_CLASSIFIER_MODEL = os.path.join(MODELS_DIR, "food_classifier", "mobilenet_v2_food101.bin")
    INDIAN_FOOD_CLASSIFIER_MODEL = os.path.join(MODELS_DIR, "food_classifier", "mobilenet_v2_indian20.pth")
    DATASET_DIR = os.path.join(PROJECT_ROOT, "dataset")

    # Confidence thresholds
    DETECTION_CONFIDENCE_THRESHOLD = 0.09
    LOW_CONFIDENCE_WARNING_THRESHOLD = 0.50
