from datetime import datetime, timezone
from typing import Any
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db


class User(db.Model):
    """User account and optional daily nutrition targets."""

    __tablename__ = "users"

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    age = db.Column(db.Integer, nullable=True)
    gender = db.Column(db.String(32), nullable=True)

    # Optional daily nutrition targets
    daily_calorie_target = db.Column(db.Float, nullable=True, default=2000.0)
    daily_protein_target = db.Column(db.Float, nullable=True, default=75.0)
    daily_carbs_target = db.Column(db.Float, nullable=True, default=250.0)
    daily_fat_target = db.Column(db.Float, nullable=True, default=65.0)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    meals = db.relationship("MealAnalysis", back_populates="user", cascade="all, delete-orphan")

    def set_password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "full_name": self.full_name,
            "email": self.email,
            "age": self.age,
            "gender": self.gender,
            "targets": {
                "calories": self.daily_calorie_target,
                "protein": self.daily_protein_target,
                "carbs": self.daily_carbs_target,
                "fat": self.daily_fat_target,
            },
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class PasswordResetToken(db.Model):
    """Stores time-limited password reset tokens and OTP codes."""

    __tablename__ = "password_reset_tokens"

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    token = db.Column(db.String(128), unique=True, nullable=False, index=True)
    otp_code = db.Column(db.String(16), nullable=True, index=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    used = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
