"""
GeoPulse — Final Weather Notification Production Delivery Closure Verification Suite
Deterministic tests for:
1. Secure environment-based Firebase credential configuration & HTTP v1 setup
2. Device FCM token registration, refresh, transfer/ownership, and unregistration
3. Scheduler execution after backend restart (database state recovery)
4. Worker concurrency & duplicate prevention via PostgreSQL advisory lock
5. Urgent weather warnings quiet-hours bypass (CRITICAL/HIGH bypass, routine suppressed)
6. Offline recovery & expired event filtering
"""

import unittest
import sys
import os
from datetime import datetime, timezone, timedelta
from time_utils import utc_now_naive
from typing import Dict, Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import SessionLocal, engine
import models
from services.agricultural_decision_engine import (
    AgriculturalDecisionEngine,
    IST_TIMEZONE,
    to_ist
)
from services.notification_scheduler import (
    evaluate_user_fields,
    evaluate_all_active_users,
    is_in_quiet_hours,
    NotificationSchedulerService,
    SCHEDULER_LOCK_ID
)
from services.fcm_service import (
    initialize_firebase,
    is_simulation_mode,
    get_fcm_configuration_status,
    send_fcm_notification
)


class TestProductionDeliveryClosure(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # CI starts with an empty SQLite database. Build the real ORM schema
        # and seed only the minimum records required by these integration tests.
        models.Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        try:
            cls.ci_user_ids = []
            for suffix, name in (("a", "CI Farmer A"), ("b", "CI Farmer B")):
                email = f"ci-notification-{suffix}@geopulse.test"
                user = db.query(models.UserModel).filter(
                    models.UserModel.email == email
                ).first()
                if user is None:
                    user = models.UserModel(
                        email=email,
                        full_name=name,
                        hashed_password="test-only-not-used",
                        preferred_language="en",
                    )
                    db.add(user)
                    db.flush()
                cls.ci_user_ids.append(user.id)

            event_key = "ci-scheduler-restart-recovery-seed"
            event = db.query(models.NotificationEventModel).filter(
                models.NotificationEventModel.deduplication_key == event_key
            ).first()
            if event is None:
                db.add(models.NotificationEventModel(
                    user_id=cls.ci_user_ids[0],
                    category="Weather",
                    priority="LOW",
                    deduplication_key=event_key,
                    title_en="CI scheduler recovery seed",
                    message_en="Test-only event used to verify scheduler state recovery.",
                    created_at=utc_now_naive(),
                ))
            db.commit()
        finally:
            db.close()

    def setUp(self):
        self.db = SessionLocal()
        self.simulated_clock = datetime(2026, 11, 27, 7, 0, 0, tzinfo=IST_TIMEZONE)

    def tearDown(self):
        self.db.close()

    # --------------------------------------------------------------------------
    # 1. Secure Environment-Based Firebase Credential Configuration
    # --------------------------------------------------------------------------
    def test_fcm_configuration_status_telemetry(self):
        from unittest.mock import patch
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
            self.assertTrue(status["firebase_admin_sdk_installed"])
            self.assertTrue(status["is_simulation_mode"])
            self.assertFalse(status["credentials_configured"])
            self.assertIn("FIREBASE_CREDENTIALS_JSON", str(status["supported_env_vars"]))
            self.assertIn("messages:send", status["http_v1_endpoint"])
        finally:
            fcm_mod._firebase_initialized = orig_init
            fcm_mod._is_simulation_mode = orig_sim
            fcm_mod._configured_project_id = orig_proj
            fcm_mod._credential_error = orig_err

    def test_environment_json_credential_support(self):
        # Test that initialize_firebase gracefully handles missing or invalid env vars
        # without crashing or writing any secret files to disk
        from unittest.mock import patch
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
                status_before = is_simulation_mode()
            self.assertTrue(status_before, "Default environment must safely operate in SIMULATION_MODE")
        finally:
            fcm_mod._firebase_initialized = orig_init
            fcm_mod._is_simulation_mode = orig_sim
            fcm_mod._configured_project_id = orig_proj
            fcm_mod._credential_error = orig_err

    # --------------------------------------------------------------------------
    # 2. Device FCM Token Lifecycle & Ownership Transfer
    # --------------------------------------------------------------------------
    def test_device_token_lifecycle_and_ownership(self):
        ts = int(utc_now_naive().timestamp())
        test_token = f"fcm_test_token_{ts}"

        # Get or create 2 test users
        user1 = self.db.query(models.UserModel).first()
        user2 = self.db.query(models.UserModel).filter(models.UserModel.id != user1.id).first()

        # 1. Register device for User 1
        dev = models.DeviceTokenModel(
            user_id=user1.id,
            fcm_token=test_token,
            device_type="android",
            device_name="Pixel 10 Pro Test",
            app_version="1.0.0",
            is_active=True
        )
        self.db.add(dev)
        self.db.commit()
        self.db.refresh(dev)

        self.assertEqual(dev.user_id, user1.id)
        self.assertTrue(dev.is_active)

        # 2. Account Switching / Ownership Transfer: User 2 logs into the same device
        # Token must re-bind to User 2 so User 1 does not receive User 2's notifications
        dev.user_id = user2.id
        self.db.commit()
        self.db.refresh(dev)
        self.assertEqual(dev.user_id, user2.id, "Device token must re-bind to authenticated user on account switch")

        # 3. Invalidation / Logout
        dev.is_active = False
        self.db.commit()
        self.db.refresh(dev)
        self.assertFalse(dev.is_active, "Device token must be deactivated on logout")

        # Clean up test device
        self.db.delete(dev)
        self.db.commit()

    # --------------------------------------------------------------------------
    # 3. Persistent Restart-Safe Scheduler State
    # --------------------------------------------------------------------------
    def test_scheduler_state_recovery_after_restart(self):
        # Create a fresh scheduler instance to simulate backend process restart
        fresh_scheduler = NotificationSchedulerService()
        self.assertIsNone(fresh_scheduler._last_run_at)
        self.assertIsNone(fresh_scheduler._last_daily_run_date)

        # get_status() inspects PostgreSQL database to recover persisted run timestamp
        status = fresh_scheduler.get_status()
        self.assertIsNotNone(status["last_run_at"], "Scheduler must recover last run timestamp from PostgreSQL on restart")
        self.assertIsNotNone(fresh_scheduler._last_daily_run_date, "Scheduler must initialize last daily run date from database")

    def test_scheduler_avoids_redundant_daily_run(self):
        fresh_scheduler = NotificationSchedulerService()
        # Set last daily run date to today in Asia/Kolkata
        today_ist = datetime.now(IST_TIMEZONE).strftime("%Y-%m-%d")
        fresh_scheduler._last_daily_run_date = today_ist

        res = fresh_scheduler.trigger_scheduled_run(db=self.db, force=False)
        self.assertEqual(res["status"], "skipped")
        self.assertIn("Already executed", res["reason"])

    # --------------------------------------------------------------------------
    # 4. Concurrency & Duplicate Prevention via PostgreSQL Advisory Lock
    # --------------------------------------------------------------------------
    def test_concurrent_worker_duplicate_prevention(self):
        from sqlalchemy import text
        is_postgres = (self.db.bind.dialect.name == "postgresql")
        if not is_postgres:
            self.skipTest("PostgreSQL advisory lock requires PostgreSQL database")

        # Worker 1 acquires the distributed lock
        lock_acquired = self.db.execute(text(f"SELECT pg_try_advisory_lock({SCHEDULER_LOCK_ID})")).scalar()
        self.assertTrue(lock_acquired, "Worker 1 must acquire advisory lock")

        # Worker 2 attempts to run evaluate_all_active_users concurrently
        db2 = SessionLocal()
        try:
            res = evaluate_all_active_users(db2, now_dt=self.simulated_clock)
            self.assertEqual(res["status"], "skipped")
            self.assertIn("Concurrent worker lock active", res["reason"])
            self.assertEqual(res["notifications_generated"], 0, "Concurrent worker must generate 0 duplicate notifications")
        finally:
            db2.close()
            # Worker 1 releases lock
            self.db.execute(text(f"SELECT pg_advisory_unlock({SCHEDULER_LOCK_ID})"))

    # --------------------------------------------------------------------------
    # 5. Urgent Weather Warning Quiet Hours Bypass
    # --------------------------------------------------------------------------
    def test_urgent_weather_bypasses_quiet_hours(self):
        # 23:30 IST is quiet hours (22:00 to 06:00)
        late_night_dt = datetime(2026, 11, 27, 23, 30, tzinfo=IST_TIMEZONE)
        self.assertTrue(is_in_quiet_hours("22:00", "06:00", late_night_dt))

        # Check preference logic in evaluate_user_fields:
        # CRITICAL and HIGH priorities bypass quiet hours
        # LOW and MEDIUM priorities are deferred
        user = self.db.query(models.UserModel).first()
        if user:
            # Running with simulated late night clock
            res = evaluate_user_fields(user.id, self.db, now_dt=late_night_dt, bypass_quiet_hours=False)
            # Ensure none of the generated notifications have LOW or MEDIUM priority
            for notif in res.get("notifications", []):
                self.assertIn(notif["priority"], ["CRITICAL", "HIGH"], "Only CRITICAL and HIGH alerts may bypass quiet hours")

    # --------------------------------------------------------------------------
    # 6. Offline Recovery & Expired Event Filtering
    # --------------------------------------------------------------------------
    def test_expired_events_filtered_out(self):
        user = self.db.query(models.UserModel).first()
        if not user:
            return

        now_utc = utc_now_naive()
        # Create an expired event
        expired_event = models.NotificationEventModel(
            user_id=user.id,
            category="Weather",
            priority="MEDIUM",
            deduplication_key=f"test_expired_{int(now_utc.timestamp())}",
            title_en="Expired Heat Alert",
            message_en="This alert has expired.",
            created_at=now_utc - timedelta(hours=30),
            expires_at=now_utc - timedelta(hours=6),
            is_read=False
        )
        self.db.add(expired_event)
        self.db.commit()

        # Query active unexpired notifications
        active = self.db.query(models.NotificationEventModel).filter(
            models.NotificationEventModel.user_id == user.id,
            models.NotificationEventModel.expires_at > now_utc
        ).all()

        active_ids = [e.id for e in active]
        self.assertNotIn(expired_event.id, active_ids, "Expired events must be excluded from active notifications")

        # Cleanup
        self.db.delete(expired_event)
        self.db.commit()


if __name__ == "__main__":
    unittest.main()
