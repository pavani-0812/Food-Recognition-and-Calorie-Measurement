import re
import secrets
from datetime import datetime, timedelta, timezone
from flask import Blueprint, g, jsonify, request
from app.extensions import db
from app.models.user import PasswordResetToken, User
from app.utils.auth_helpers import create_access_token, token_required

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SPECIAL_CHAR_REGEX = re.compile(r"[^A-Za-z0-9\s]")


def _validate_email(email: str) -> bool:
    return bool(email and EMAIL_REGEX.match(email))


def validate_strong_password(password: str) -> str | None:
    """
    Enforce strong password rules:
    - Minimum 8 characters
    - At least one uppercase letter
    - At least one lowercase letter
    - At least one numerical digit
    - At least one special character
    """
    if not password or len(password) < 8:
        return "Password must be at least 8 characters long."
    if not any(ch.isupper() for ch in password):
        return "Password must include at least one uppercase letter."
    if not any(ch.islower() for ch in password):
        return "Password must include at least one lowercase letter."
    if not any(ch.isdigit() for ch in password):
        return "Password must include at least one numerical digit."
    if not SPECIAL_CHAR_REGEX.search(password):
        return "Password must include at least one special character (e.g. !@#$%^&*)."
    return None


def _find_valid_reset_entry(code_or_token: str, email: str = "") -> tuple[PasswordResetToken | None, str | None]:
    """Locate and validate an unused, unexpired password reset entry by token or OTP."""
    code = (code_or_token or "").strip()
    if not code:
        return None, "Reset code or OTP is required."

    query = PasswordResetToken.query.filter(
        PasswordResetToken.used.is_(False),
        (PasswordResetToken.token == code) | (PasswordResetToken.otp_code == code),
    )
    if email:
        user = User.query.filter_by(email=email.strip().lower()).first()
        if not user:
            return None, "No account found with that email address."
        query = query.filter(PasswordResetToken.user_id == user.id)

    entry = query.order_by(PasswordResetToken.created_at.desc()).first()
    if not entry:
        return None, "Invalid or already used reset code / OTP."

    expires_at = entry.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) > expires_at:
        return None, "Reset code / OTP has expired. Please request a new one."

    return entry, None


@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}

    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    confirm_password = data.get("confirm_password") or ""
    age = data.get("age")
    gender = (data.get("gender") or "").strip() or None

    if len(full_name) < 2:
        return jsonify({"error": "Full name must be at least 2 characters."}), 400
    if not _validate_email(email):
        return jsonify({"error": "Please provide a valid email address."}), 400

    pw_err = validate_strong_password(password)
    if pw_err:
        return jsonify({"error": pw_err}), 400
    if password != confirm_password:
        return jsonify({"error": "Password and confirm password do not match."}), 400

    parsed_age = None
    if age not in (None, ""):
        try:
            parsed_age = int(age)
            if parsed_age < 1 or parsed_age > 120:
                return jsonify({"error": "Age must be between 1 and 120."}), 400
        except (TypeError, ValueError):
            return jsonify({"error": "Age must be a valid integer."}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "An account with this email already exists."}), 409

    user = User(
        full_name=full_name,
        email=email,
        age=parsed_age,
        gender=gender,
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    token = create_access_token(user.id, remember_me=False)
    return jsonify({
        "message": "Account created successfully.",
        "token": token,
        "user": user.to_dict(),
    }), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    remember_me = bool(data.get("remember_me", False))

    if not _validate_email(email) or not password:
        return jsonify({"error": "Email and password are required."}), 400

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        return jsonify({"error": "Invalid email or password."}), 401

    token = create_access_token(user.id, remember_me=remember_me)
    return jsonify({
        "message": "Login successful.",
        "token": token,
        "user": user.to_dict(),
    }), 200


@auth_bp.route("/logout", methods=["POST"])
@token_required
def logout():
    return jsonify({"message": "Logged out successfully."}), 200


@auth_bp.route("/profile", methods=["GET", "PUT"])
@token_required
def profile():
    user: User = g.current_user
    if request.method == "GET":
        return jsonify({"user": user.to_dict()}), 200

    data = request.get_json(silent=True) or {}
    if "full_name" in data:
        full_name = (data.get("full_name") or "").strip()
        if len(full_name) < 2:
            return jsonify({"error": "Full name must be at least 2 characters."}), 400
        user.full_name = full_name

    if "age" in data:
        age_val = data.get("age")
        if age_val in (None, ""):
            user.age = None
        else:
            try:
                parsed_age = int(age_val)
                if parsed_age < 1 or parsed_age > 120:
                    return jsonify({"error": "Age must be between 1 and 120."}), 400
                user.age = parsed_age
            except (TypeError, ValueError):
                return jsonify({"error": "Age must be a valid integer."}), 400

    if "gender" in data:
        user.gender = (data.get("gender") or "").strip() or None

    targets = data.get("targets")
    if isinstance(targets, dict):
        for field, attr in [
            ("calories", "daily_calorie_target"),
            ("protein", "daily_protein_target"),
            ("carbs", "daily_carbs_target"),
            ("fat", "daily_fat_target"),
        ]:
            if field in targets:
                val = targets[field]
                if val in (None, ""):
                    setattr(user, attr, None)
                else:
                    try:
                        num = float(val)
                        if num < 0:
                            return jsonify({"error": f"Target {field} cannot be negative."}), 400
                        setattr(user, attr, num)
                    except (TypeError, ValueError):
                        return jsonify({"error": f"Target {field} must be numeric."}), 400

    db.session.commit()
    return jsonify({"message": "Profile updated successfully.", "user": user.to_dict()}), 200


@auth_bp.route("/forgot-password", methods=["POST"])
def forgot_password():
    """Verify registered email and generate a secure time-limited OTP and reset token."""
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    if not _validate_email(email):
        return jsonify({"error": "Please enter a valid email address."}), 400

    user = User.query.filter_by(email=email).first()
    if not user:
        return jsonify({"error": "No account is registered with that email address."}), 404

    # Invalidate previous unused reset tokens for this user
    PasswordResetToken.query.filter_by(user_id=user.id, used=False).update({"used": True})

    otp_code = f"{secrets.randbelow(900000) + 100000}"
    token_str = secrets.token_urlsafe(24)
    reset_entry = PasswordResetToken(
        user_id=user.id,
        token=token_str,
        otp_code=otp_code,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
        used=False,
    )
    db.session.add(reset_entry)
    db.session.commit()

    return jsonify({
        "message": "Verification OTP and reset link generated (valid for 15 minutes).",
        "reset_available": True,
        "otp": otp_code,
        "reset_token": token_str,
        "reset_link": f"/login?reset_token={token_str}&email={email}",
    }), 200


@auth_bp.route("/verify-reset-token", methods=["POST"])
def verify_reset_token():
    """Verify OTP or reset token before allowing password reset."""
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    code = (data.get("code") or data.get("token") or data.get("otp") or "").strip()

    entry, err = _find_valid_reset_entry(code, email=email)
    if err or entry is None:
        return jsonify({"error": err or "Invalid reset code.", "verified": False}), 400

    user = User.query.get(entry.user_id)
    if not user:
        return jsonify({"error": "Account not found.", "verified": False}), 404

    return jsonify({
        "verified": True,
        "message": "Verification successful. You can now set a new password.",
        "email": user.email,
        "token": entry.token,
    }), 200


@auth_bp.route("/reset-password", methods=["POST"])
def reset_password():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    token_str = (data.get("token") or data.get("code") or data.get("otp") or "").strip()
    new_password = data.get("new_password") or ""
    confirm_password = data.get("confirm_password") or ""

    entry, err = _find_valid_reset_entry(token_str, email=email)
    if err or entry is None:
        return jsonify({"error": err or "Invalid reset code."}), 400

    pw_err = validate_strong_password(new_password)
    if pw_err:
        return jsonify({"error": pw_err}), 400
    if new_password != confirm_password:
        return jsonify({"error": "New password and confirm password do not match."}), 400

    user = User.query.get(entry.user_id)
    if not user:
        return jsonify({"error": "Account not found."}), 404

    if user.check_password(new_password):
        return jsonify({"error": "New password must be different from your current password."}), 400

    user.set_password(new_password)
    PasswordResetToken.query.filter_by(user_id=user.id, used=False).update({"used": True})
    db.session.commit()
    return jsonify({"message": "Password reset successfully. Please sign in with your new password."}), 200
