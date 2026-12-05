import os
import logging
import uuid
from typing import Dict, Any, Optional, List
from datetime import datetime

logger = logging.getLogger("geopulse.fcm")

# Flag for Firebase Admin initialization
_firebase_initialized = False
_is_simulation_mode = True
_configured_project_id: Optional[str] = None
_credential_error: Optional[str] = None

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
    from firebase_admin import credentials, messaging
    _has_firebase_sdk = True
except ImportError:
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
        }

    # Stringify all data values for FCM compliance
    safe_data = {str(k): str(v) for k, v in (data or {}).items()}
    safe_data["category"] = category
    safe_data["priority"] = priority
    safe_data["click_action"] = "OPEN_NOTIFICATION_CENTER"

    if is_simulation_mode() or not _has_firebase_sdk:
        # Local Development & Testing Simulation Mode
        simulated_msg_id = f"projects/geopulse-farm/messages/sim-{uuid.uuid4().hex[:12]}"
        logger.info(
            f"[FCM SIMULATION] Push dispatched successfully!\n"
            f"  Target Token: {token[:20]}...\n"
            f"  Channel: {channel_id} | Priority: {priority}\n"
            f"  Title: {title}\n"
            f"  Body: {body}\n"
            f"  Data Payload: {safe_data}\n"
            f"  Simulated Message ID: {simulated_msg_id}"
        )
        return {
            "status": "simulated",
            "message_id": simulated_msg_id,
            "channel_id": channel_id,
            "error": None
        }

    try:
        # Construct Android notification payload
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
            token=token,
            android=android_config
        )

        response = messaging.send(message)
        logger.info(f"[FCM Service] FCM message delivered successfully to token {token[:15]}... Message ID: {response}")
        return {
            "status": "sent",
            "message_id": response,
            "channel_id": channel_id,
            "error": None
        }

    except messaging.UnregisteredError as ue:
        logger.warning(f"[FCM Service] Stale/unregistered token detected: {token[:15]}... - {ue}")
        return {
            "status": "unregistered",
            "message_id": None,
            "channel_id": channel_id,
            "error": f"Token unregistered or app uninstalled: {ue}"
        }
    except messaging.SenderIdMismatchError as se:
        logger.error(f"[FCM Service] Sender ID mismatch for token: {se}")
        return {
            "status": "unregistered",
            "message_id": None,
            "channel_id": channel_id,
            "error": f"Sender ID mismatch: {se}"
        }
    except Exception as exc:
        err_str = str(exc)
        if "not found" in err_str.lower() or "unregistered" in err_str.lower() or "registration-token-not-registered" in err_str.lower():
            logger.warning(f"[FCM Service] Stale token identified from error response: {token[:15]}... - {err_str}")
            return {
                "status": "unregistered",
                "message_id": None,
                "channel_id": channel_id,
                "error": err_str
            }
        logger.error(f"[FCM Service] FCM delivery failure: {exc}")
        return {
            "status": "failed",
            "message_id": None,
            "channel_id": channel_id,
            "error": str(exc)
        }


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
        logger.info(f"[FCM SIMULATION] Multicast push dispatched successfully to {len(valid_tokens)} device tokens.")
        return {
            "status": "simulated",
            "channel_id": channel_id,
            "total_tokens": len(valid_tokens),
            "success_count": len(valid_tokens),
            "failure_count": 0,
            "unregistered_tokens": [],
            "responses": responses
        }

    try:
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

        if hasattr(messaging, "send_each_for_multicast"):
            batch_resp = messaging.send_each_for_multicast(multicast_msg)
        else:
            batch_resp = messaging.send_multicast(multicast_msg)

        unregistered = []
        responses = []
        for idx, resp in enumerate(batch_resp.responses):
            token = valid_tokens[idx]
            if resp.success:
                responses.append({
                    "token": token,
                    "status": "sent",
                    "message_id": resp.message_id
                })
            else:
                exc = resp.exception
                err_text = str(exc)
                is_unreg = (
                    isinstance(exc, (messaging.UnregisteredError, messaging.SenderIdMismatchError))
                    or "not found" in err_text.lower()
                    or "unregistered" in err_text.lower()
                    or "registration-token-not-registered" in err_text.lower()
                )
                if is_unreg:
                    unregistered.append(token)
                responses.append({
                    "token": token,
                    "status": "unregistered" if is_unreg else "failed",
                    "error": err_text
                })

        return {
            "status": "sent" if batch_resp.success_count > 0 else "failed",
            "channel_id": channel_id,
            "total_tokens": len(valid_tokens),
            "success_count": batch_resp.success_count,
            "failure_count": batch_resp.failure_count,
            "unregistered_tokens": unregistered,
            "responses": responses
        }

    except Exception as exc:
        logger.error(f"[FCM Service] Multicast delivery failed: {exc}")
        return {
            "status": "failed",
            "channel_id": channel_id,
            "total_tokens": len(valid_tokens),
            "success_count": 0,
            "failure_count": len(valid_tokens),
            "unregistered_tokens": [],
            "error": str(exc),
            "responses": [{"token": t, "status": "failed", "error": str(exc)} for t in valid_tokens]
        }
