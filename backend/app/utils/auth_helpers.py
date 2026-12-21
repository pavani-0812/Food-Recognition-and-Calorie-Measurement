import functools
from datetime import datetime, timedelta, timezone
import jwt
from flask import current_app, g, request, jsonify
from app.models.user import User


def create_access_token(user_id: int, remember_me: bool = False) -> str:
    """Create a signed JWT token for the authenticated user."""
    delta = (
        current_app.config["JWT_REMEMBER_EXPIRATION_DELTA"]
        if remember_me
        else current_app.config["JWT_EXPIRATION_DELTA"]
    )
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + delta,
    }
    return jwt.encode(payload, current_app.config["JWT_SECRET_KEY"], algorithm="HS256")


def decode_access_token(token: str) -> dict | None:
    """Decode and validate a JWT token."""
    try:
        return jwt.decode(
            token,
            current_app.config["JWT_SECRET_KEY"],
            algorithms=["HS256"],
        )
    except jwt.InvalidTokenError:
        return None


def token_required(fn):
    """Protect API endpoints with Bearer JWT authentication."""

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return jsonify({"error": "Authentication required. Missing Bearer token."}), 401

        token = auth_header.split(" ", 1)[1].strip()
        payload = decode_access_token(token)
        if not payload or "sub" not in payload:
            return jsonify({"error": "Invalid or expired authentication token."}), 401

        user = User.query.get(int(payload["sub"]))
        if not user:
            return jsonify({"error": "Authenticated user account not found."}), 401

        g.current_user = user
        return fn(*args, **kwargs)

    return wrapper
