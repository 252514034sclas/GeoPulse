import os
import logging
import time
import uuid
from typing import Dict, Any, Optional, List
from datetime import datetime

logger = logging.getLogger("geopulse.fcm")

# Flag for Firebase Admin initialization
_firebase_initialized = False
_is_simulation_mode = True
_configured_project_id: Optional[str] = None
_credential_error: Optional[str] = None

_TRANSIENT_BACKOFF_SECONDS = (0.5, 1.5)

_CHANNEL_MAP = {
    "Irrigation": "geopulse_irrigation",
    "Weather": "geopulse_weather",
    "Spraying": "geopulse_weather",
    "CropHealth": "geopulse_crop_health",
    "Agronomy": "geopulse_agronomy",
    "Inspection": "geopulse_agronomy",
}

try:
    import firebase_admin
    from firebase_admin import credentials, messaging, exceptions as fb_exc
    _has_firebase_sdk = True
except ImportError:
    fb_exc = None
    _has_firebase_sdk = False
    logger.warning("[FCM Service] firebase_admin not installed. Running in simulation mode.")


def _resolve_channel_id(priority: str, category: str) -> str:
    if priority == "CRITICAL" or category in ("Critical", "SevereWeather"):
        return "geopulse_critical"
    return _CHANNEL_MAP.get(category, "geopulse_agronomy")


def _validate_service_account_dict(cert_dict: Any) -> Optional[str]:
    if not isinstance(cert_dict, dict):
        return "Credential JSON must be an object."
    if cert_dict.get("type") != "service_account":
        return "Credential JSON 'type' must be 'service_account'."
    for req_field in ("project_id", "private_key", "client_email"):
        if not str(cert_dict.get(req_field) or "").strip():
            return f"Missing required service account field: {req_field}"
    return None


def _init_firebase_app(cred: Any) -> None:
    try:
        firebase_admin.get_app()
    except ValueError:
        firebase_admin.initialize_app(cred)


def initialize_firebase() -> bool:
    """
    Initialize Firebase Admin SDK with service account credentials if provided.
    Supports secure environment-based credentials without writing secrets to disk:
    1. FIREBASE_CREDENTIALS_JSON or FIREBASE_SERVICE_ACCOUNT_KEY (raw or base64 JSON string)
    2. FIREBASE_CREDENTIALS or GOOGLE_APPLICATION_CREDENTIALS (file path)
    If credentials are not configured or invalid, falls back safely to Local Simulation Mode.
    """
    global _firebase_initialized, _is_simulation_mode, _configured_project_id, _credential_error

    if _firebase_initialized:
        return not _is_simulation_mode

    _configured_project_id = None
    _credential_error = None

    if not _has_firebase_sdk:
        _firebase_initialized = True
        _is_simulation_mode = True
        _credential_error = "firebase_admin SDK package is not installed."
        logger.warning("[FCM Service] firebase_admin SDK not installed. Running in simulation mode.")
        return False

    # 1. Environment variable: JSON content (raw string or base64 encoded)
    cred_json_str = os.getenv("FIREBASE_CREDENTIALS_JSON") or os.getenv("FIREBASE_SERVICE_ACCOUNT_KEY")
    if cred_json_str and cred_json_str.strip():
        try:
            import json
            import base64
            cleaned = cred_json_str.strip()
            if not cleaned.startswith("{"):
                try:
                    cleaned = base64.b64decode(cleaned).decode("utf-8")
                except Exception:
                    pass
            cert_dict = json.loads(cleaned)
            err = _validate_service_account_dict(cert_dict)
            if err:
                raise ValueError(err)
            cred = credentials.Certificate(cert_dict)
            _init_firebase_app(cred)
            _configured_project_id = str(cert_dict.get("project_id"))
            _firebase_initialized = True
            _is_simulation_mode = False
            logger.info("[FCM Service] Firebase Admin SDK initialized for project '%s' via environment JSON.", _configured_project_id)
            return True
        except Exception as e:
            _credential_error = f"Invalid Firebase JSON credential configuration ({type(e).__name__})."
            logger.error("[FCM Service] Failed to initialize Firebase Admin SDK from environment JSON (%s).", type(e).__name__)

    # 2. Environment variable: File path
    cred_path = os.getenv("FIREBASE_CREDENTIALS") or os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if cred_path and cred_path.strip():
        clean_path = cred_path.strip()
        if not os.path.exists(clean_path):
            _credential_error = "Configured Firebase credentials file path does not exist."
            logger.error("[FCM Service] Firebase credentials file path not found.")
        else:
            try:
                import json
                with open(clean_path, "r", encoding="utf-8") as fh:
                    cert_dict = json.load(fh)
                err = _validate_service_account_dict(cert_dict)
                if err:
                    raise ValueError(err)
                cred = credentials.Certificate(clean_path)
                _init_firebase_app(cred)
                _configured_project_id = str(cert_dict.get("project_id"))
                _firebase_initialized = True
                _is_simulation_mode = False
                logger.info("[FCM Service] Firebase Admin SDK initialized for project '%s' from credentials file.", _configured_project_id)
                return True
            except Exception as e:
                _credential_error = f"Invalid Firebase credentials file ({type(e).__name__}). Falling back to simulation mode."
                logger.error("[FCM Service] Failed to initialize Firebase Admin SDK from credentials file (%s).", type(e).__name__)

    _firebase_initialized = True
    _is_simulation_mode = True
    logger.info("[FCM Service] Production Firebase credentials not configured in environment. Operating in Local Simulation Mode.")
    return False


def is_simulation_mode() -> bool:
    """Return whether FCM service is running in local simulation mode."""
    if not _firebase_initialized:
        initialize_firebase()
    return _is_simulation_mode


def get_fcm_configuration_status() -> Dict[str, Any]:
    """Return real-time Firebase Admin SDK configuration and delivery mode without exposing secrets."""
    sim = is_simulation_mode()
    return {
        "firebase_admin_sdk_installed": _has_firebase_sdk,
        "firebase_admin_sdk_version": getattr(firebase_admin, "__version__", None) if _has_firebase_sdk else None,
        "is_simulation_mode": sim,
        "credentials_configured": not sim,
        "project_id": _configured_project_id,
        "credential_validation_error": _credential_error,
        "supported_env_vars": [
            "FIREBASE_CREDENTIALS_JSON (raw JSON or base64 encoded string)",
            "FIREBASE_SERVICE_ACCOUNT_KEY (raw JSON or base64 encoded string)",
            "FIREBASE_CREDENTIALS (file path)",
            "GOOGLE_APPLICATION_CREDENTIALS (file path)"
        ],
        "active_credential_source": "ENVIRONMENT_VARIABLE" if not sim else "NONE_SIMULATION",
        "http_v1_endpoint": f"https://fcm.googleapis.com/v1/projects/{_configured_project_id or '{project_id}'}/messages:send",
        "notes": "Remote push requires Google Service Account with 'Firebase Cloud Messaging API (V1)' enabled and 'Firebase Admin SDK Administrator Service Agent' role."
    }


def _mask_token(token: Optional[str]) -> str:
    if not token:
        return "<empty>"
    clean = token.strip()
    if len(clean) <= 16:
        return f"{clean[:4]}***"
    return f"{clean[:10]}...{clean[-6:]}"


def _extract_http_status(exc: Exception) -> Optional[int]:
    resp = getattr(exc, "http_response", None)
    return getattr(resp, "status_code", None)


def _classify_fcm_exception(exc: Exception, channel_id: str) -> Dict[str, Any]:
    """Classify Firebase Admin / HTTP v1 errors uniformly across single and multicast sends."""
    err_str = str(exc)
    err_lower = err_str.lower()
    http_status = _extract_http_status(exc)
    err_code = getattr(exc, "code", None)

    is_unreg_exc = _has_firebase_sdk and isinstance(
        exc, (messaging.UnregisteredError, messaging.SenderIdMismatchError)
    )
    if _has_firebase_sdk and fb_exc is not None:
        is_not_found = isinstance(exc, fb_exc.NotFoundError)
        is_invalid_arg = isinstance(exc, fb_exc.InvalidArgumentError)
        is_unauth = isinstance(exc, fb_exc.UnauthenticatedError)
        is_perm = isinstance(exc, fb_exc.PermissionDeniedError)
        is_quota = isinstance(exc, (fb_exc.ResourceExhaustedError,))
        is_transient = isinstance(exc, (fb_exc.UnavailableError, fb_exc.InternalError, fb_exc.DeadlineExceededError))
    else:
        is_not_found = is_invalid_arg = is_unauth = is_perm = is_quota = is_transient = False

    if _has_firebase_sdk and isinstance(exc, messaging.QuotaExceededError):
        is_quota = True
    if _has_firebase_sdk and isinstance(exc, messaging.ThirdPartyAuthError):
        is_unauth = True

    if (
        is_unreg_exc
        or is_not_found
        or http_status == 404
        or "requested entity was not found" in err_lower
        or "unregistered" in err_lower
        or "registration-token-not-registered" in err_lower
        or "sender id mismatch" in err_lower
    ):
        return {
            "status": "unregistered",
            "message_id": None,
            "channel_id": channel_id,
            "http_status": http_status or (403 if "sender id" in err_lower else 404),
            "error_code": err_code or "UNREGISTERED",
            "retryable": False,
            "should_deactivate": True,
            "error": err_str if is_not_found or "not found" in err_lower else f"Token unregistered or sender mismatch: {err_str}",
        }

    if (
        is_invalid_arg
        or http_status == 400
        or "not a valid fcm registration token" in err_lower
        or "invalid registration token" in err_lower
    ):
        token_bad = "registration token" in err_lower or "invalid argument" in err_lower or "token" in err_lower
        return {
            "status": "invalid_token" if token_bad else "failed",
            "message_id": None,
            "channel_id": channel_id,
            "http_status": http_status or 400,
            "error_code": err_code or "INVALID_ARGUMENT",
            "retryable": False,
            "should_deactivate": token_bad,
            "error": err_str,
        }

    if is_unauth or http_status == 401:
        return {
            "status": "auth_error",
            "message_id": None,
            "channel_id": channel_id,
            "http_status": http_status or 401,
            "error_code": err_code or "UNAUTHENTICATED",
            "retryable": False,
            "should_deactivate": False,
            "error": f"Firebase authentication failed (HTTP {http_status or 401}): check service account key.",
        }

    if is_perm or http_status == 403:
        return {
            "status": "permission_denied",
            "message_id": None,
            "channel_id": channel_id,
            "http_status": http_status or 403,
            "error_code": err_code or "PERMISSION_DENIED",
            "retryable": False,
            "should_deactivate": False,
            "error": f"Firebase permission denied (HTTP {http_status or 403}): verify FCM API V1 and IAM role.",
        }

    if is_quota or http_status == 429 or "quota" in err_lower or "rate limit" in err_lower:
        return {
            "status": "failed",
            "message_id": None,
            "channel_id": channel_id,
            "http_status": http_status or 429,
            "error_code": err_code or "RESOURCE_EXHAUSTED",
            "retryable": True,
            "should_deactivate": False,
            "error": err_str,
        }

    if is_transient or http_status in (500, 502, 503, 504):
        return {
            "status": "failed",
            "message_id": None,
            "channel_id": channel_id,
            "http_status": http_status or 503,
            "error_code": err_code or "UNAVAILABLE",
            "retryable": True,
            "should_deactivate": False,
            "error": err_str,
        }

    return {
        "status": "failed",
        "message_id": None,
        "channel_id": channel_id,
        "http_status": http_status,
        "error_code": err_code or type(exc).__name__,
        "retryable": False,
        "should_deactivate": False,
        "error": err_str,
    }


def send_fcm_notification(
    token: str,
    title: str,
    body: str,
    data: Optional[Dict[str, str]] = None,
    priority: str = "HIGH",
    category: str = "Irrigation"
) -> Dict[str, Any]:
    """
    Send an intelligent push notification to an individual device FCM token.
    
    Android Channels:
    - geopulse_irrigation: Soil moisture & FAO-56 irrigation advisories
    - geopulse_weather: Severe weather, spray windows & rain warnings
    - geopulse_crop_health: Sentinel-2 NDVI & vegetation decline alerts
    - geopulse_agronomy: Fertilizer, sowing & field inspection tasks
    """
    if not _firebase_initialized:
        initialize_firebase()

    # Map category and priority to specific Android notification channel
    channel_id = _resolve_channel_id(priority, category)

    if not token or not token.strip():
        return {
            "status": "failed",
            "error": "Empty or invalid FCM device registration token",
            "message_id": None,
            "channel_id": channel_id,
            "http_status": 400,
        }

    clean_token = token.strip()

    # Stringify all data values for FCM compliance
    safe_data = {str(k): str(v) for k, v in (data or {}).items()}
    safe_data["category"] = category
    safe_data["priority"] = priority
    safe_data["click_action"] = "OPEN_NOTIFICATION_CENTER"

    if is_simulation_mode() or not _has_firebase_sdk:
        # Local Development & Testing Simulation Mode (no sensitive payload content logged)
        simulated_msg_id = f"projects/geopulse-farm/messages/sim-{uuid.uuid4().hex[:12]}"
        logger.info(
            "[FCM SIMULATION] Dispatch simulated (token=%s, channel=%s, priority=%s, category=%s, msg_id=%s)",
            _mask_token(clean_token),
            channel_id,
            priority,
            category,
            simulated_msg_id,
        )
        return {
            "status": "simulated",
            "message_id": simulated_msg_id,
            "channel_id": channel_id,
            "error": None
        }

    android_config = messaging.AndroidConfig(
        priority="high" if priority in ["HIGH", "CRITICAL"] else "normal",
        notification=messaging.AndroidNotification(
            channel_id=channel_id,
            icon="ic_stat_geopulse_leaf",
            color="#2E7D32",
            sound="default",
            click_action="OPEN_NOTIFICATION_CENTER",
            tag=f"{category.lower()}_{data.get('field_id', 'general') if data else 'general'}"
        )
    )

    message = messaging.Message(
        notification=messaging.Notification(
            title=title,
            body=body
        ),
        data=safe_data,
        token=clean_token,
        android=android_config
    )

    max_attempts = len(_TRANSIENT_BACKOFF_SECONDS) + 1
    for attempt in range(max_attempts):
        try:
            response = messaging.send(message)
            logger.info("[FCM Service] Delivered to %s (channel=%s, message_id=%s)", _mask_token(clean_token), channel_id, response)
            return {
                "status": "sent",
                "message_id": response,
                "channel_id": channel_id,
                "http_status": 200,
                "error": None
            }
        except Exception as exc:
            classified = _classify_fcm_exception(exc, channel_id)
            if classified["retryable"] and attempt < len(_TRANSIENT_BACKOFF_SECONDS):
                wait_s = _TRANSIENT_BACKOFF_SECONDS[attempt]
                logger.warning(
                    "[FCM Service] Transient HTTP %s for %s (%s). Retrying in %.1fs...",
                    classified.get("http_status"),
                    _mask_token(clean_token),
                    classified.get("error_code"),
                    wait_s,
                )
                time.sleep(wait_s)
                continue

            if classified["should_deactivate"]:
                logger.warning(
                    "[FCM Service] Permanent invalid/unregistered token %s (%s): %s",
                    _mask_token(clean_token),
                    classified.get("error_code"),
                    classified.get("error"),
                )
            else:
                logger.error(
                    "[FCM Service] Delivery failed (%s, HTTP %s): %s",
                    classified.get("error_code"),
                    classified.get("http_status"),
                    classified.get("error"),
                )
            return classified


def send_multicast_fcm_notification(
    tokens: List[str],
    title: str,
    body: str,
    data: Optional[Dict[str, str]] = None,
    priority: str = "HIGH",
    category: str = "Irrigation"
) -> Dict[str, Any]:
    """
    Send an intelligent push notification to multiple device tokens (multicast).
    Provides structured outcome metrics and extracts invalid/unregistered tokens
    so calling services can automatically mark them inactive in the database.
    """
    if not _firebase_initialized:
        initialize_firebase()

    # Map category and priority to specific Android notification channel
    channel_id = _resolve_channel_id(priority, category)

    valid_tokens = [t.strip() for t in tokens if t and t.strip()]
    if not valid_tokens:
        return {
            "status": "failed",
            "channel_id": channel_id,
            "total_tokens": 0,
            "success_count": 0,
            "failure_count": 0,
            "unregistered_tokens": [],
            "invalid_tokens": [],
            "error": "No valid device registration tokens provided",
            "responses": []
        }

    safe_data = {str(k): str(v) for k, v in (data or {}).items()}
    safe_data["category"] = category
    safe_data["priority"] = priority
    safe_data["click_action"] = "OPEN_NOTIFICATION_CENTER"

    if is_simulation_mode() or not _has_firebase_sdk:
        responses = []
        for tok in valid_tokens:
            sim_id = f"projects/geopulse-farm/messages/sim-{uuid.uuid4().hex[:12]}"
            responses.append({
                "token": tok,
                "status": "simulated",
                "message_id": sim_id
            })
        logger.info("[FCM SIMULATION] Multicast dispatch simulated for %d device tokens.", len(valid_tokens))
        return {
            "status": "simulated",
            "channel_id": channel_id,
            "total_tokens": len(valid_tokens),
            "success_count": len(valid_tokens),
            "failure_count": 0,
            "unregistered_tokens": [],
            "invalid_tokens": [],
            "responses": responses
        }

    android_config = messaging.AndroidConfig(
        priority="high" if priority in ["HIGH", "CRITICAL"] else "normal",
        notification=messaging.AndroidNotification(
            channel_id=channel_id,
            icon="ic_stat_geopulse_leaf",
            color="#2E7D32",
            sound="default",
            click_action="OPEN_NOTIFICATION_CENTER",
            tag=f"{category.lower()}_{data.get('field_id', 'general') if data else 'general'}"
        )
    )

    multicast_msg = messaging.MulticastMessage(
        notification=messaging.Notification(
            title=title,
            body=body
        ),
        data=safe_data,
        tokens=valid_tokens,
        android=android_config
    )

    max_attempts = len(_TRANSIENT_BACKOFF_SECONDS) + 1
    for attempt in range(max_attempts):
        try:
            if hasattr(messaging, "send_each_for_multicast"):
                batch_resp = messaging.send_each_for_multicast(multicast_msg)
            else:
                batch_resp = messaging.send_multicast(multicast_msg)

            unregistered = []
            invalid_tokens = []
            responses = []
            for idx, resp in enumerate(batch_resp.responses):
                token = valid_tokens[idx]
                if resp.success:
                    responses.append({
                        "token": token,
                        "status": "sent",
                        "message_id": resp.message_id,
                        "http_status": 200,
                    })
                else:
                    classified = _classify_fcm_exception(resp.exception, channel_id)
                    if classified["should_deactivate"]:
                        unregistered.append(token)
                        if classified["status"] == "invalid_token":
                            invalid_tokens.append(token)
                    responses.append({
                        "token": token,
                        "status": classified["status"],
                        "http_status": classified.get("http_status"),
                        "error_code": classified.get("error_code"),
                        "should_deactivate": classified["should_deactivate"],
                        "error": classified["error"],
                    })

            return {
                "status": "sent" if batch_resp.success_count > 0 else "failed",
                "channel_id": channel_id,
                "total_tokens": len(valid_tokens),
                "success_count": batch_resp.success_count,
                "failure_count": batch_resp.failure_count,
                "unregistered_tokens": unregistered,
                "invalid_tokens": invalid_tokens,
                "responses": responses
            }
        except Exception as exc:
            classified = _classify_fcm_exception(exc, channel_id)
            if classified["retryable"] and attempt < len(_TRANSIENT_BACKOFF_SECONDS):
                time.sleep(_TRANSIENT_BACKOFF_SECONDS[attempt])
                continue
            logger.error("[FCM Service] Multicast delivery failed (%s): %s", classified.get("error_code"), classified.get("error"))
            return {
                "status": classified["status"],
                "channel_id": channel_id,
                "http_status": classified.get("http_status"),
                "error_code": classified.get("error_code"),
                "total_tokens": len(valid_tokens),
                "success_count": 0,
                "failure_count": len(valid_tokens),
                "unregistered_tokens": [],
                "invalid_tokens": [],
                "error": classified["error"],
                "responses": [{"token": t, "status": classified["status"], "error": classified["error"]} for t in valid_tokens]
            }
