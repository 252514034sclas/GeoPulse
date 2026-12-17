import unittest
from unittest.mock import MagicMock, patch
import os
import sys
from datetime import datetime, timedelta
from time_utils import utc_now_naive

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import SessionLocal
import models
from services.fcm_service import (
    send_fcm_notification,
    send_multicast_fcm_notification,
    get_fcm_configuration_status,
    is_simulation_mode,
    initialize_firebase
)
from services.agricultural_decision_engine import (
    AgriculturalDecisionEngine,
    IST_TIMEZONE,
    to_ist
)
from services.notification_scheduler import (
    evaluate_user_fields,
    is_in_quiet_hours
)


class TestFCMRealIntegration(unittest.TestCase):
    """
    Verification suite for Phase 1 & 2 requirements:
    - 5 Notification channels (geopulse_critical, geopulse_weather, geopulse_irrigation, geopulse_crop_health, geopulse_agronomy)
    - Multi-device & multicast push delivery
    - Stale / unregistered token deactivation
    - Quiet hours (22:00-06:00 IST) emergency bypass
    - Dual English & Tamil coverage for all 7 rules
    """

    def setUp(self):
        self.db = SessionLocal()

    def tearDown(self):
        self.db.close()

    # -------------------------------------------------------------------------
    # 1. Five Channel Verification & Priority Routing
    # -------------------------------------------------------------------------
    def test_01_channel_routing(self):
        """Verify that priority CRITICAL and categories route to the exact 5 specified channels."""
        with patch("services.fcm_service.is_simulation_mode", return_value=True):
            # Critical priority -> geopulse_critical
            res_crit = send_fcm_notification("test_tok_1", "Heatwave", "Extreme Heat", priority="CRITICAL", category="Weather")
            self.assertEqual(res_crit["channel_id"], "geopulse_critical")

            # Severe weather category -> geopulse_critical
            res_severe = send_fcm_notification("test_tok_2", "Storm", "Severe Storm", priority="HIGH", category="SevereWeather")
            self.assertEqual(res_severe["channel_id"], "geopulse_critical")

            # Weather category -> geopulse_weather
            res_weather = send_fcm_notification("test_tok_3", "Rain", "Rain Forecast", priority="HIGH", category="Weather")
            self.assertEqual(res_weather["channel_id"], "geopulse_weather")

            # Spraying category -> geopulse_weather
            res_spray = send_fcm_notification("test_tok_4", "Spray", "Wind alert", priority="MEDIUM", category="Spraying")
            self.assertEqual(res_spray["channel_id"], "geopulse_weather")

            # Irrigation category -> geopulse_irrigation
            res_irr = send_fcm_notification("test_tok_5", "Irrigation", "Water needed", priority="HIGH", category="Irrigation")
            self.assertEqual(res_irr["channel_id"], "geopulse_irrigation")

            # CropHealth category -> geopulse_crop_health
            res_crop = send_fcm_notification("test_tok_6", "Vigor", "NDVI drop", priority="HIGH", category="CropHealth")
            self.assertEqual(res_crop["channel_id"], "geopulse_crop_health")

            # Agronomy / default category -> geopulse_agronomy
            res_agro = send_fcm_notification("test_tok_7", "Stage", "Tillering stage", priority="MEDIUM", category="Agronomy")
            self.assertEqual(res_agro["channel_id"], "geopulse_agronomy")

    # -------------------------------------------------------------------------
    # 2. Multicast FCM Delivery Support
    # -------------------------------------------------------------------------
    def test_02_multicast_fcm_delivery(self):
        """Verify multicast push delivery across multiple tokens with simulation fallback."""
        tokens = ["fcm_tok_pixel_1", "fcm_tok_galaxy_2", "fcm_tok_tablet_3"]
        with patch("services.fcm_service.is_simulation_mode", return_value=True):
            result = send_multicast_fcm_notification(
                tokens=tokens,
                title="Field Advisory",
                body="Inspect parcel",
                data={"field_id": "101"},
                priority="HIGH",
                category="CropHealth"
            )
        self.assertIn(result["status"], ["simulated", "sent"])
        self.assertEqual(result["total_tokens"], 3)
        self.assertEqual(result["success_count"], 3)
        self.assertEqual(result["failure_count"], 0)
        self.assertEqual(result["channel_id"], "geopulse_crop_health")
        self.assertEqual(len(result["responses"]), 3)

    def test_03_multicast_empty_tokens(self):
        """Verify multicast safely handles empty token list."""
        result = send_multicast_fcm_notification(
            tokens=[],
            title="Empty Test",
            body="Test body"
        )
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["total_tokens"], 0)

    # -------------------------------------------------------------------------
    # 3. Multi-Device Registration & Multi-Device Delivery
    # -------------------------------------------------------------------------
    def test_04_multi_device_delivery_per_farmer(self):
        """Verify that a farmer with multiple active registered devices receives notifications on all devices."""
        user = self.db.query(models.UserModel).first()
        self.assertIsNotNone(user, "User required in database for test")

        ts = int(utc_now_naive().timestamp())
        tok1 = f"multi_tok_phone_{ts}"
        tok2 = f"multi_tok_tablet_{ts}"

        dev1 = models.DeviceTokenModel(
            user_id=user.id,
            fcm_token=tok1,
            device_type="android",
            device_name="Farmer Phone",
            is_active=True
        )
        dev2 = models.DeviceTokenModel(
            user_id=user.id,
            fcm_token=tok2,
            device_type="android",
            device_name="Farmer Tablet",
            is_active=True
        )
        self.db.add_all([dev1, dev2])
        self.db.commit()

        field = self.db.query(models.FieldModel).filter(models.FieldModel.user_id == user.id).first()
        if not field:
            field = models.FieldModel(
                user_id=user.id,
                name="Test Multi-Device Field",
                crop_type="Paddy (Rice)",
                area_acres=2.5,
                soil_type="Clay Loam",
                latitude=10.78,
                longitude=79.13,
                sowing_date=(utc_now_naive() - timedelta(days=20)).strftime("%Y-%m-%d")
            )
            self.db.add(field)
            self.db.commit()
            self.db.refresh(field)

        # Mock evaluate_field to ensure a fresh, non-deduplicated alert is generated
        with patch("services.notification_scheduler.AgriculturalDecisionEngine.evaluate_field") as mock_eval:
            mock_eval.return_value = [{
                "category": "Weather",
                "priority": "HIGH",
                "deduplication_key": f"test_multi_dev_dedup_{ts}",
                "title_en": "Multi-Device Alert",
                "title_ta": "பல சாதன எச்சரிக்கை",
                "message_en": "Alert dispatched to all active devices",
                "message_ta": "அனைத்து சாதனங்களுக்கும் எச்சரிக்கை அனுப்பப்பட்டது",
                "action_needed": "Verify Multi-device sync",
                "recommended_datetime": "Immediate",
                "reason": "Test multi-device dispatch",
                "source": "GeoPulse Test Suite",
                "confidence": "High (99%)",
                "expires_at": utc_now_naive() + timedelta(hours=2)
            }]
            res = evaluate_user_fields(user.id, self.db, target_field_id=field.id, bypass_quiet_hours=True)

        self.assertGreaterEqual(res["notifications_generated_count"], 1)

        deliveries = self.db.query(models.NotificationDeliveryModel).filter(
            models.NotificationDeliveryModel.device_id.in_([dev1.id, dev2.id])
        ).all()
        self.assertGreaterEqual(len(deliveries), 2, "Deliveries must be recorded for both active devices")

        # Cleanup test devices
        self.db.delete(dev1)
        self.db.delete(dev2)
        self.db.commit()

    # -------------------------------------------------------------------------
    # 4. Stale / Unregistered Token Deactivation
    # -------------------------------------------------------------------------
    def test_05_stale_token_deactivation(self):
        """Verify that when an FCM delivery returns status 'unregistered', the device token is deactivated."""
        user = self.db.query(models.UserModel).first()
        ts = int(utc_now_naive().timestamp())
        stale_tok = f"stale_fcm_tok_{ts}"

        stale_dev = models.DeviceTokenModel(
            user_id=user.id,
            fcm_token=stale_tok,
            device_type="android",
            device_name="Old Decommissioned Phone",
            is_active=True
        )
        self.db.add(stale_dev)
        self.db.commit()
        self.db.refresh(stale_dev)

        field = self.db.query(models.FieldModel).filter(models.FieldModel.user_id == user.id).first()

        # Simulate push service returning unregistered on candidate alert
        with patch("services.notification_scheduler.AgriculturalDecisionEngine.evaluate_field") as mock_engine, \
             patch("services.notification_scheduler.send_fcm_notification") as mock_send:
            mock_engine.return_value = [{
                "category": "Weather",
                "priority": "HIGH",
                "deduplication_key": f"test_stale_dedup_{ts}",
                "title_en": "Stale Token Test",
                "title_ta": "செயலற்ற டோக்கன் சோதனை",
                "message_en": "Testing token deactivation",
                "message_ta": "டோக்கன் நீக்க சோதனை",
                "action_needed": "Deactivate Stale Device",
                "recommended_datetime": "Today",
                "reason": "Test deactivation logic",
                "source": "GeoPulse Test Suite",
                "confidence": "High (99%)",
                "expires_at": utc_now_naive() + timedelta(hours=2)
            }]
            mock_send.return_value = {
                "status": "unregistered",
                "message_id": None,
                "error": "Token unregistered or app uninstalled"
            }

            evaluate_user_fields(user.id, self.db, target_field_id=field.id, bypass_quiet_hours=True)

        self.db.refresh(stale_dev)
        self.assertFalse(stale_dev.is_active, "Device token must be deactivated when FCM returns 'unregistered'")

        # Cleanup
        self.db.delete(stale_dev)
        self.db.commit()

    # -------------------------------------------------------------------------
    # 5. Truthful FCM Status Endpoint Reporting
    # -------------------------------------------------------------------------
    def test_06_fcm_status_truthful_telemetry(self):
        """Verify FCM configuration status truthfully reports simulation mode vs live credentials."""
        import services.fcm_service as fcm_mod

        orig_init, orig_sim, orig_proj, orig_err = (
            fcm_mod._firebase_initialized,
            fcm_mod._is_simulation_mode,
            fcm_mod._configured_project_id,
            fcm_mod._credential_error,
        )
        try:
            fcm_mod._firebase_initialized = False
            fcm_mod._is_simulation_mode = True
            with patch.dict(os.environ, {}, clear=False):
                for key in ("FIREBASE_CREDENTIALS_JSON", "FIREBASE_SERVICE_ACCOUNT_KEY", "FIREBASE_CREDENTIALS", "GOOGLE_APPLICATION_CREDENTIALS"):
                    os.environ.pop(key, None)
                status = get_fcm_configuration_status()
            self.assertIn("firebase_admin_sdk_installed", status)
            self.assertIn("is_simulation_mode", status)
            self.assertIn("credentials_configured", status)
            self.assertIn("supported_env_vars", status)
            self.assertIn("http_v1_endpoint", status)
            # When credentials are not configured in test environment
            self.assertTrue(status["is_simulation_mode"])
            self.assertFalse(status["credentials_configured"])
        finally:
            fcm_mod._firebase_initialized = orig_init
            fcm_mod._is_simulation_mode = orig_sim
            fcm_mod._configured_project_id = orig_proj
            fcm_mod._credential_error = orig_err

    # -------------------------------------------------------------------------
    # 6. Bilingual Coverage (English & Tamil) for All 7 Rules
    # -------------------------------------------------------------------------
    def test_07_all_seven_rules_bilingual_coverage(self):
        """Verify all 7 decision rules produce valid English and Tamil content, answering the 4 farmer questions."""
        now_dt = to_ist(datetime(2026, 11, 27, 8, 30, tzinfo=IST_TIMEZONE))

        class MockField:
            id = 999
            name = "Kaveri Delta Parcel"
            crop_type = "Paddy (Rice)"
            soil_type = "Clay Loam"
            area_acres = 2.0
            sowing_date = (now_dt - timedelta(days=22)).strftime("%Y-%m-%d")

        # Weather scenario: rain forecast + heatwave to trigger rules 2 & 6
        mock_weather = {
            "status": "LIVE_SUCCESS",
            "temperature_c": 39.0,
            "humidity_percent": 70.0,
            "wind_speed_kmh": 36.0,
            "wind_gusts_kmh": 46.0,
            "precipitation_mm": 12.0,
            "rain_next_24h_mm": 45.0,
            "weather_code": 95,
            "timestamp": now_dt.isoformat()
        }

        mock_soil = MagicMock()
        mock_soil.moisture_percentage = 40.0
        mock_soil.recorded_date = now_dt.strftime("%Y-%m-%d")

        mock_satellite = MagicMock()
        mock_satellite.ndvi_value = 0.38
        mock_satellite.health_status = "Stressed"
        mock_satellite.recorded_date = now_dt.strftime("%Y-%m-%d")

        alerts = AgriculturalDecisionEngine.evaluate_field(
            field=MockField(),
            weather=mock_weather,
            soil_moisture=mock_soil,
            satellite_record=mock_satellite,
            current_time=now_dt
        )

        self.assertGreaterEqual(len(alerts), 4, "Must generate multiple agronomic alerts across categories")

        for alert in alerts:
            # 1. Bilingual titles
            self.assertTrue(alert["title_en"] and len(alert["title_en"]) > 5)
            self.assertTrue(alert["title_ta"] and len(alert["title_ta"]) > 5)

            # 2. Bilingual messages
            self.assertTrue(alert["message_en"] and len(alert["message_en"]) > 10)
            self.assertTrue(alert["message_ta"] and len(alert["message_ta"]) > 10)

            # 3. What to do (action_needed)
            self.assertTrue(alert["action_needed"] and len(alert["action_needed"]) > 0)

            # 4. When to do it (recommended_datetime)
            self.assertTrue(alert["recommended_datetime"] and len(alert["recommended_datetime"]) > 0)

            # 5. Why to do it & Risk of ignoring (reason)
            self.assertTrue(alert["reason"] and len(alert["reason"]) > 10)

            # 6. Scientific source & confidence
            self.assertTrue(alert["source"])
            self.assertTrue(alert["confidence"])

    # -------------------------------------------------------------------------
    # 7. Configured vs Unconfigured Firebase Admin SDK Lifecycle
    # -------------------------------------------------------------------------
    def test_08_configured_and_unconfigured_fcm_states(self):
        """Verify live HTTP v1 path (with mocked Admin SDK) vs honest simulation fallback."""
        import json as _json
        import services.fcm_service as fcm_mod

        orig_init = fcm_mod._firebase_initialized
        orig_sim = fcm_mod._is_simulation_mode
        orig_proj = fcm_mod._configured_project_id
        orig_err = fcm_mod._credential_error
        try:
            # A. Unconfigured environment -> truthful simulation mode
            fcm_mod._firebase_initialized = False
            fcm_mod._is_simulation_mode = True
            with patch.dict(os.environ, {}, clear=False):
                for key in ("FIREBASE_CREDENTIALS_JSON", "FIREBASE_SERVICE_ACCOUNT_KEY", "FIREBASE_CREDENTIALS", "GOOGLE_APPLICATION_CREDENTIALS"):
                    os.environ.pop(key, None)
                status_unconf = fcm_mod.get_fcm_configuration_status()
                self.assertTrue(status_unconf["is_simulation_mode"])
                self.assertFalse(status_unconf["credentials_configured"])
                sim_res = fcm_mod.send_fcm_notification("tok_sim", "Alert", "Body", priority="HIGH", category="Weather")
                self.assertEqual(sim_res["status"], "simulated")
                self.assertIn("/messages/sim-", sim_res["message_id"])

            # B. Configured service account JSON -> live SDK send + UnregisteredError handling
            fcm_mod._firebase_initialized = False
            fcm_mod._is_simulation_mode = True
            fake_sa = _json.dumps({
                "type": "service_account",
                "project_id": "geopulse-app-2026",
                "private_key_id": "test-key-id",
                "private_key": "-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQCtest\n-----END PRIVATE KEY-----\n",
                "client_email": "firebase-adminsdk@geopulse-app-2026.iam.gserviceaccount.com",
                "token_uri": "https://oauth2.googleapis.com/token",
            })
            with patch.dict(os.environ, {"FIREBASE_CREDENTIALS_JSON": fake_sa}), \
                 patch.object(fcm_mod.credentials, "Certificate", return_value=MagicMock()), \
                 patch.object(fcm_mod.firebase_admin, "initialize_app", return_value=MagicMock()), \
                 patch.object(fcm_mod.messaging, "send", return_value="projects/geopulse-app-2026/messages/1764660000123"):
                status_conf = fcm_mod.get_fcm_configuration_status()
                self.assertFalse(status_conf["is_simulation_mode"])
                self.assertTrue(status_conf["credentials_configured"])
                live_res = fcm_mod.send_fcm_notification(
                    "real_device_token_abc",
                    "Irrigation Advisory",
                    "Apply 15 mm irrigation",
                    data={"field_id": "202"},
                    priority="HIGH",
                    category="Irrigation",
                )
                self.assertEqual(live_res["status"], "sent")
                self.assertEqual(live_res["message_id"], "projects/geopulse-app-2026/messages/1764660000123")
                self.assertEqual(live_res["channel_id"], "geopulse_irrigation")

            with patch.object(fcm_mod.messaging, "send", side_effect=fcm_mod.messaging.UnregisteredError("Requested entity was not found.")):
                unreg_res = fcm_mod.send_fcm_notification("stale_token_xyz", "Alert", "Body", priority="CRITICAL", category="Weather")
                self.assertEqual(unreg_res["status"], "unregistered")
                self.assertIsNone(unreg_res["message_id"])
                self.assertEqual(unreg_res["channel_id"], "geopulse_critical")

            with patch.object(fcm_mod.messaging, "send", side_effect=RuntimeError("transient error")):
                fail_res = fcm_mod.send_fcm_notification("valid_looking_token", "Alert", "Body", priority="HIGH", category="Irrigation")
                self.assertEqual(fail_res["status"], "failed")
                self.assertIsNone(fail_res["message_id"])
                self.assertEqual(fail_res["channel_id"], "geopulse_irrigation")

            empty_res = fcm_mod.send_fcm_notification("", "Alert", "Body", priority="HIGH", category="CropHealth")
            self.assertEqual(empty_res["status"], "failed")
            self.assertIsNone(empty_res["message_id"])
            self.assertEqual(empty_res["channel_id"], "geopulse_crop_health")

            empty_multi = fcm_mod.send_multicast_fcm_notification([], "Alert", "Body", priority="HIGH", category="Agronomy")
            self.assertEqual(empty_multi["status"], "failed")
            self.assertEqual(empty_multi["channel_id"], "geopulse_agronomy")

            # C. Malformed service account JSON -> safe fallback with diagnostic error and no secret leak
            fcm_mod._firebase_initialized = False
            fcm_mod._is_simulation_mode = True
            with patch.dict(os.environ, {"FIREBASE_CREDENTIALS_JSON": '{"type":"invalid_type","private_key":"SECRET_SHOULD_NOT_LEAK"}'}, clear=False):
                for key in ("FIREBASE_SERVICE_ACCOUNT_KEY", "FIREBASE_CREDENTIALS", "GOOGLE_APPLICATION_CREDENTIALS"):
                    os.environ.pop(key, None)
                bad_status = fcm_mod.get_fcm_configuration_status()
                self.assertTrue(bad_status["is_simulation_mode"])
                self.assertFalse(bad_status["credentials_configured"])
                self.assertIsNotNone(bad_status["credential_validation_error"])
                self.assertNotIn("SECRET_SHOULD_NOT_LEAK", str(bad_status))
        finally:
            fcm_mod._firebase_initialized = orig_init
            fcm_mod._is_simulation_mode = orig_sim
            fcm_mod._configured_project_id = orig_proj
            fcm_mod._credential_error = orig_err

    def test_09_multicast_scheduler_delivery_persistence_and_cleanup(self):
        """Verify scheduler uses multicast for multiple devices, persists delivery status, and deactivates invalid tokens."""
        ts = int(utc_now_naive().timestamp()) + 100
        user = models.UserModel(
            email=f"fcm_multi_{ts}@geopulse.test",
            full_name="Multicast Farmer",
            hashed_password="hash",
            farm_name="Multi Farm",
            preferred_language="en",
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)

        dev1 = models.DeviceTokenModel(user_id=user.id, fcm_token=f"tok_ok_{ts}", is_active=True)
        dev2 = models.DeviceTokenModel(user_id=user.id, fcm_token=f"tok_stale_{ts}", is_active=True)
        field = models.FieldModel(
            user_id=user.id,
            name="Delta Plot",
            crop_type="Paddy",
            area_acres=2.0,
            latitude=10.785,
            longitude=79.1345,
        )
        self.db.add_all([dev1, dev2, field])
        self.db.commit()
        self.db.refresh(dev1)
        self.db.refresh(dev2)

        mock_alert = [{
            "field_id": field.id,
            "category": "Irrigation",
            "priority": "HIGH",
            "deduplication_key": f"irr_multi_{ts}",
            "title_en": "Irrigation Due",
            "title_ta": "நீர்ப்பாசனம்",
            "message_en": "Apply 20 mm irrigation.",
            "message_ta": "20 மி.மீ நீர்ப்பாசனம் செய்யவும்.",
            "action_needed": "Irrigate",
            "recommended_datetime": "Tomorrow 06:00 IST",
            "input_quantity": "20 mm",
            "reason": "RAW threshold reached.",
            "source": "FAO-56",
            "source_data_timestamp": "2026-12-01",
            "confidence": "HIGH",
            "expires_at": None,
        }]
        multi_reply = {
            "status": "sent",
            "channel_id": "geopulse_irrigation",
            "total_tokens": 2,
            "success_count": 1,
            "failure_count": 1,
            "unregistered_tokens": [dev2.fcm_token],
            "responses": [
                {"token": dev1.fcm_token, "status": "sent", "message_id": "projects/geopulse-app-2026/messages/ok1"},
                {"token": dev2.fcm_token, "status": "unregistered", "error": "Requested entity was not found."},
            ],
        }
        try:
            with patch("services.notification_scheduler.OpenMeteoAdapter.get_forecast", return_value={"status": "LIVE_SUCCESS"}), \
                 patch("services.notification_scheduler.AgriculturalDecisionEngine.evaluate_field", return_value=mock_alert), \
                 patch("services.notification_scheduler.send_multicast_fcm_notification", return_value=multi_reply) as mock_multi:
                summary = evaluate_user_fields(user.id, self.db, bypass_quiet_hours=True)
                self.assertEqual(mock_multi.call_count, 1)
                self.assertEqual(summary["notifications_sent_count"], 2)
                self.db.refresh(dev1)
                self.db.refresh(dev2)
                self.assertTrue(dev1.is_active)
                self.assertFalse(dev2.is_active)
                deliveries = self.db.query(models.NotificationDeliveryModel).filter(
                    models.NotificationDeliveryModel.device_id.in_([dev1.id, dev2.id])
                ).all()
                self.assertEqual({d.device_id: d.status for d in deliveries}, {dev1.id: "sent", dev2.id: "unregistered"})
        finally:
            self.db.query(models.NotificationDeliveryModel).filter(
                models.NotificationDeliveryModel.device_id.in_([dev1.id, dev2.id])
            ).delete(synchronize_session=False)
            self.db.query(models.NotificationEventModel).filter(
                models.NotificationEventModel.user_id == user.id
            ).delete(synchronize_session=False)
            self.db.query(models.FieldModel).filter(models.FieldModel.user_id == user.id).delete(synchronize_session=False)
            self.db.query(models.DeviceTokenModel).filter(models.DeviceTokenModel.user_id == user.id).delete(synchronize_session=False)
            self.db.query(models.NotificationPreferenceModel).filter(models.NotificationPreferenceModel.user_id == user.id).delete(synchronize_session=False)
            self.db.query(models.UserModel).filter(models.UserModel.id == user.id).delete(synchronize_session=False)
            self.db.commit()

    def test_10_http_error_classification_and_transient_retries(self):
        """Verify 400/401/403 permanent handling vs bounded transient retries on 429/503."""
        from unittest.mock import patch
        from firebase_admin import exceptions as fb_exc
        import services.fcm_service as fcm_mod

        orig_init, orig_sim, orig_proj = (
            fcm_mod._firebase_initialized,
            fcm_mod._is_simulation_mode,
            fcm_mod._configured_project_id,
        )
        try:
            fcm_mod._firebase_initialized = True
            fcm_mod._is_simulation_mode = False
            fcm_mod._configured_project_id = "com-geopulse-app-1b5ef"

            # 1. HTTP 400 InvalidArgumentError -> 'invalid_token', should_deactivate=True, NO retry
            err_400 = fb_exc.InvalidArgumentError("The registration token is not a valid FCM registration token")
            with patch.object(fcm_mod.messaging, "send", side_effect=err_400) as send_400:
                res_400 = fcm_mod.send_fcm_notification("bad_tok_xyz_1234567890", "T", "B")
                self.assertEqual(send_400.call_count, 1)
                self.assertEqual(res_400["status"], "invalid_token")
                self.assertTrue(res_400["should_deactivate"])
                self.assertEqual(res_400["http_status"], 400)

            # 2. HTTP 401 UnauthenticatedError -> 'auth_error', should_deactivate=False, NO retry
            err_401 = fb_exc.UnauthenticatedError("Invalid OAuth token")
            with patch.object(fcm_mod.messaging, "send", side_effect=err_401) as send_401:
                res_401 = fcm_mod.send_fcm_notification("good_tok_xyz_1234567890", "T", "B")
                self.assertEqual(send_401.call_count, 1)
                self.assertEqual(res_401["status"], "auth_error")
                self.assertFalse(res_401["should_deactivate"])
                self.assertEqual(res_401["http_status"], 401)

            # 3. HTTP 403 PermissionDeniedError -> 'permission_denied', should_deactivate=False, NO retry
            err_403 = fb_exc.PermissionDeniedError("FCM API disabled")
            with patch.object(fcm_mod.messaging, "send", side_effect=err_403) as send_403:
                res_403 = fcm_mod.send_fcm_notification("good_tok_xyz_1234567890", "T", "B")
                self.assertEqual(send_403.call_count, 1)
                self.assertEqual(res_403["status"], "permission_denied")
                self.assertFalse(res_403["should_deactivate"])

            # 4. HTTP 503 UnavailableError -> transient retry succeeds on 2nd call
            err_503 = fb_exc.UnavailableError("Backend timeout")
            with patch("services.fcm_service.time.sleep") as mock_sleep, \
                 patch.object(fcm_mod.messaging, "send", side_effect=[err_503, "projects/com-geopulse-app-1b5ef/messages/ok_retry"]) as send_503:
                res_503 = fcm_mod.send_fcm_notification("good_tok_xyz_1234567890", "T", "B")
                self.assertEqual(send_503.call_count, 2)
                self.assertEqual(mock_sleep.call_count, 1)
                self.assertEqual(res_503["status"], "sent")

            # 5. Bounded retry stops after max attempts on persistent 429 QuotaExceededError
            err_429 = fcm_mod.messaging.QuotaExceededError("Rate exceeded")
            with patch("services.fcm_service.time.sleep") as mock_sleep2, \
                 patch.object(fcm_mod.messaging, "send", side_effect=err_429) as send_429:
                res_429 = fcm_mod.send_fcm_notification("good_tok_xyz_1234567890", "T", "B")
                self.assertEqual(send_429.call_count, 3)
                self.assertEqual(mock_sleep2.call_count, 2)
                self.assertEqual(res_429["status"], "failed")
                self.assertTrue(res_429["retryable"])
        finally:
            fcm_mod._firebase_initialized = orig_init
            fcm_mod._is_simulation_mode = orig_sim
            fcm_mod._configured_project_id = orig_proj


if __name__ == "__main__":
    unittest.main()
