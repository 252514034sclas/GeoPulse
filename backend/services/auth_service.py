import hashlib
import hmac
import os
import json
import base64
import logging
import re
import secrets
import time
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import func
from sqlalchemy.orm import Session

import models
from database import get_db

logger = logging.getLogger("geopulse.auth")

_INSECURE_SECRET_DEFAULTS = {
    "geopulse_agricultural_intelligence_secret_key_2026",
    "geopulse_agricultural_intelligence_secret_key_change_in_production_2026",
}
_MIN_SECRET_LENGTH = 16
_MAX_TOKEN_LIFETIME_SECONDS = 60 * 60 * 24 * 30  # 30 days


def get_secret_key() -> str:
    """Return a configured SECRET_KEY or fail safely (never use a silent default)."""
    key = os.getenv("SECRET_KEY", "").strip()
    if not key:
        raise RuntimeError(
            "SECRET_KEY is not configured. Set a strong SECRET_KEY in backend/.env "
            "or the process environment before starting the API."
        )
    if len(key) < _MIN_SECRET_LENGTH:
        raise RuntimeError(f"SECRET_KEY is too short; use at least {_MIN_SECRET_LENGTH} characters.")
    if key in _INSECURE_SECRET_DEFAULTS or any(
        marker in key.lower()
        for marker in ("change_in_production", "your_secret", "replace_with", "development_secret")
    ):
        raise RuntimeError(
            "SECRET_KEY is a known development placeholder. Generate a unique random secret "
            "before starting GeoPulse; do not use the example value."
        )
    return key


def validate_secret_configuration() -> None:
    """Called at startup so a missing SECRET_KEY fails the process safely."""
    get_secret_key()


ALGORITHM = os.getenv("ALGORITHM", "HS256").strip().upper()
if ALGORITHM != "HS256":
    raise RuntimeError("Only HS256 is supported by the built-in HMAC JWT implementation.")


def _load_token_expiry_seconds() -> int:
    raw = os.getenv("ACCESS_TOKEN_EXPIRE_SECONDS", str(60 * 60 * 24 * 7))
    try:
        value = int(raw)
    except (TypeError, ValueError) as exc:
        raise RuntimeError("ACCESS_TOKEN_EXPIRE_SECONDS must be an integer.") from exc
    if value <= 0 or value > _MAX_TOKEN_LIFETIME_SECONDS:
        raise RuntimeError(
            f"ACCESS_TOKEN_EXPIRE_SECONDS must be between 1 and {_MAX_TOKEN_LIFETIME_SECONDS} seconds."
        )
    return value


ACCESS_TOKEN_EXPIRE_SECONDS = _load_token_expiry_seconds()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)

DEFAULT_PBKDF2_ITERATIONS = 600000  # OWASP Recommended standard for PBKDF2-HMAC-SHA256
PASSWORD_RESET_TOKEN_TTL_SECONDS = 1800  # 30 minutes
_COMMON_WEAK_PASSWORDS = {
    "password",
    "password1",
    "password123",
    "passw0rd",
    "12345678",
    "123456789",
    "1234567890",
    "qwerty123",
    "qwertyui",
    "letmein1",
    "welcome1",
    "admin123",
    "geopulse",
    "geopulse123",
    "iloveyou1",
    "abcdefg1",
}


def validate_password_strength(password: str, email: Optional[str] = None) -> None:
    """Enforce consistent password complexity across registration and reset flows."""
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if len(password) > 128:
        raise ValueError("Password must not exceed 128 characters.")
    lower = password.strip().lower()
    if lower in _COMMON_WEAK_PASSWORDS:
        raise ValueError("Choose a stronger password; common passwords are not allowed.")
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise ValueError("Password must include at least one letter and one number.")
    if email:
        clean_email = email.strip().lower()
        local_part = clean_email.split("@")[0] if "@" in clean_email else clean_email
        if clean_email and clean_email in lower:
            raise ValueError("Password must not contain your email address.")
        if len(local_part) >= 4 and local_part in lower:
            raise ValueError("Password must not contain your email username.")


def generate_reset_token() -> str:
    """Generate a high-entropy URL-safe single-use reset token."""
    return secrets.token_urlsafe(32)


def hash_reset_token(token: str) -> str:
    """Return SHA-256 hex digest of a raw reset token for database storage/lookup."""
    return hashlib.sha256((token or "").encode("utf-8")).hexdigest()


def hash_password(password: str, iterations: int = DEFAULT_PBKDF2_ITERATIONS) -> str:
    """
    Hash password securely using PBKDF2 with SHA-256, 16-byte cryptographically secure random salt,
    and OWASP-recommended 600,000 iterations.
    Format: pbkdf2:sha256:<iterations>$<salt_hex>$<key_hex>
    """
    salt = os.urandom(16)
    key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"pbkdf2:sha256:{iterations}${salt.hex()}${key.hex()}"

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify plain text password against stored hash with backward compatibility
    for legacy 100,000-iteration hashes and modern 600,000-iteration hashes.
    """
    try:
        if hashed_password.startswith("pbkdf2:sha256:"):
            # Format: pbkdf2:sha256:<iterations>$<salt_hex>$<key_hex>
            prefix, salt_hex, key_hex = hashed_password.split("$")
            iterations = int(prefix.split(":")[-1])
            salt = bytes.fromhex(salt_hex)
            expected_key = bytes.fromhex(key_hex)
            computed_key = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), salt, iterations)
            return hmac.compare_digest(expected_key, computed_key)
        else:
            # Legacy format: <salt_hex>$<key_hex> (100,000 iterations)
            parts = hashed_password.split("$")
            if len(parts) != 2:
                return False
            salt = bytes.fromhex(parts[0])
            expected_key = bytes.fromhex(parts[1])
            computed_key = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), salt, 100000)
            return hmac.compare_digest(expected_key, computed_key)
    except Exception:
        return False

def password_needs_rehash(hashed_password: str) -> bool:
    """Check if stored hash is using legacy iterations or format and should be upgraded."""
    if not hashed_password.startswith("pbkdf2:sha256:"):
        return True
    try:
        prefix = hashed_password.split("$")[0]
        iterations = int(prefix.split(":")[-1])
        return iterations < DEFAULT_PBKDF2_ITERATIONS
    except Exception:
        return True

def base64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode('utf-8')

def base64url_decode(data: str) -> bytes:
    padding = '=' * (4 - (len(data) % 4)) if (len(data) % 4) != 0 else ''
    return base64.urlsafe_b64decode((data + padding).encode('utf-8'))

def create_access_token(data: dict, expires_delta_seconds: Optional[int] = None) -> str:
    """Create a standard signed JWT token using HMAC-SHA256."""
    header = {"alg": ALGORITHM, "typ": "JWT"}
    to_encode = data.copy()
    exp = int(time.time()) + (expires_delta_seconds or ACCESS_TOKEN_EXPIRE_SECONDS)
    to_encode.update({"exp": exp})

    header_b64 = base64url_encode(json.dumps(header).encode('utf-8'))
    payload_b64 = base64url_encode(json.dumps(to_encode).encode('utf-8'))
    signing_input = f"{header_b64}.{payload_b64}".encode('utf-8')
    signature = hmac.new(get_secret_key().encode('utf-8'), signing_input, hashlib.sha256).digest()
    sig_b64 = base64url_encode(signature)

    return f"{header_b64}.{payload_b64}.{sig_b64}"

def decode_access_token(token: str) -> Optional[dict]:
    """Decode and verify a signed JWT token."""
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        header_b64, payload_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{payload_b64}".encode('utf-8')
        expected_sig = hmac.new(get_secret_key().encode('utf-8'), signing_input, hashlib.sha256).digest()
        provided_sig = base64url_decode(sig_b64)

        if not hmac.compare_digest(expected_sig, provided_sig):
            return None

        payload = json.loads(base64url_decode(payload_b64).decode('utf-8'))
        if payload.get("exp", 0) < int(time.time()):
            return None  # Token expired

        return payload
    except Exception:
        return None

def _resolve_active_user_from_payload(payload: Optional[dict], db: Session) -> Optional[models.UserModel]:
    """Lookup user case-insensitively and enforce server-side session token_version."""
    if not payload or "sub" not in payload:
        return None
    if payload.get("scope") == "password_reset":
        return None
    clean_sub = str(payload["sub"]).strip().lower()
    if not clean_sub:
        return None
    user = db.query(models.UserModel).filter(func.lower(models.UserModel.email) == clean_sub).first()
    if user is None:
        return None

    current_version = int(getattr(user, "token_version", 1) or 1)
    token_version = payload.get("tv")
    if token_version is None:
        if current_version != 1:
            return None
    else:
        try:
            if int(token_version) != current_version:
                return None
        except (TypeError, ValueError):
            return None
    return user


def get_current_user_optional(token: Optional[str] = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> Optional[models.UserModel]:
    """Get authenticated user if valid Bearer token present, otherwise None."""
    if token:
        payload = decode_access_token(token)
        return _resolve_active_user_from_payload(payload, db)
    return None


def get_current_user_strict(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> models.UserModel:
    """Strict authentication dependency requiring valid Bearer token."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise credentials_exception
    payload = decode_access_token(token)
    user = _resolve_active_user_from_payload(payload, db)
    if user is None:
        raise credentials_exception
    return user
