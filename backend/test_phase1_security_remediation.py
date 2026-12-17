import concurrent.futures
import os
import unittest
import uuid
from datetime import timedelta
from time_utils import utc_now_naive
from unittest.mock import patch

from fastapi.testclient import TestClient

os.environ.setdefault("SECRET_KEY", "phase1-test-secret-key-at-least-32-bytes-long-0000")

import main  # noqa: E402
import models  # noqa: E402
from database import SessionLocal  # noqa: E402
from services.auth_service import hash_reset_token  # noqa: E402
from services.rate_limiter import rate_limiter  # noqa: E402


class TestPhase1SecurityRemediation(unittest.TestCase):
    """Phase 1 regression tests for P0 password reset, session revocation & enumeration protection."""

    def setUp(self):
        self.client = TestClient(main.app)
        self.db = SessionLocal()
        rate_limiter._requests.clear()
        self.email = f"Phase1.Farmer.{uuid.uuid4().hex[:8]}@GeoPulse.Test"
        self.password = "InitialPass2026!"
        res = self.client.post(
            "/api/v1/auth/register",
            json={
                "email": self.email,
                "password": self.password,
                "full_name": "Phase1 Security Farmer",
                "farm_name": "Delta Security Plot",
            },
        )
        self.assertEqual(res.status_code, 200, res.text)
        self.initial_token = res.json()["access_token"]
        self.user_id = res.json()["user"]["id"]

    def tearDown(self):
        try:
            user = self.db.query(models.UserModel).filter(models.UserModel.id == self.user_id).first()
            if user:
                self.db.delete(user)
                self.db.commit()
        finally:
            self.db.close()

    def _issue_token_via_forgot_password(self, email_input: str):
        captured = {}

        def _fake_send(to_email: str, raw_token: str):
            captured["to"] = to_email
            captured["raw_token"] = raw_token
            return True, None

        with patch("main.is_smtp_configured", return_value=True), patch(
            "main.send_password_reset_email", side_effect=_fake_send
        ):
            res = self.client.post("/api/v1/auth/forgot-password", json={"email": email_input})
        return res, captured.get("raw_token")

    def test_01_single_use_hashed_reset_token_and_replay_blocked(self):
        res, raw_token = self._issue_token_via_forgot_password(self.email.upper())
        self.assertEqual(res.status_code, 200)
        self.assertIsNotNone(raw_token)

        # Database must store only the SHA-256 hash, never the raw reset token
        expected_hash = hash_reset_token(raw_token)
        row = (
            self.db.query(models.PasswordResetTokenModel)
            .filter(models.PasswordResetTokenModel.user_id == self.user_id)
            .order_by(models.PasswordResetTokenModel.id.desc())
            .first()
        )
        self.assertIsNotNone(row)
        self.assertEqual(row.token_hash, expected_hash)
        self.assertNotEqual(row.token_hash, raw_token)
        self.assertIsNone(row.used_at)

        # First consumption succeeds
        first_reset = self.client.post(
            "/api/v1/auth/reset-password",
            json={"token": raw_token, "new_password": "UpdatedPass2026!"},
        )
        self.assertEqual(first_reset.status_code, 200, first_reset.text)
        self.assertEqual(first_reset.json()["status"], "PASSWORD_RESET")

        # Replay of the exact same token fails cleanly
        second_reset = self.client.post(
            "/api/v1/auth/reset-password",
            json={"token": raw_token, "new_password": "HijackPass2026!"},
        )
        self.assertEqual(second_reset.status_code, 400)

    def test_02_expired_invalid_and_superseded_tokens_rejected(self):
        _, older_token = self._issue_token_via_forgot_password(self.email)
        _, newer_token = self._issue_token_via_forgot_password(self.email)

        # Superseding token issuance invalidates previous unconsumed token
        res_old = self.client.post(
            "/api/v1/auth/reset-password",
            json={"token": older_token, "new_password": "ShouldFail2026!"},
        )
        self.assertEqual(res_old.status_code, 400)

        # Force expiration on newer token and verify rejection
        newer_row = (
            self.db.query(models.PasswordResetTokenModel)
            .filter(models.PasswordResetTokenModel.token_hash == hash_reset_token(newer_token))
            .first()
        )
        newer_row.expires_at = utc_now_naive() - timedelta(minutes=1)
        self.db.commit()

        res_expired = self.client.post(
            "/api/v1/auth/reset-password",
            json={"token": newer_token, "new_password": "ShouldFail2026!"},
        )
        self.assertEqual(res_expired.status_code, 400)

        # Invalid/random token rejected cleanly
        res_bad = self.client.post(
            "/api/v1/auth/reset-password",
            json={"token": "not-a-valid-reset-token-123456", "new_password": "ShouldFail2026!"},
        )
        self.assertEqual(res_bad.status_code, 400)

    def test_03_concurrent_reset_token_reuse_allows_only_one_winner(self):
        _, raw_token = self._issue_token_via_forgot_password(self.email)
        self.assertIsNotNone(raw_token)

        def _attempt_reset(pwd: str) -> int:
            c = TestClient(main.app)
            r = c.post("/api/v1/auth/reset-password", json={"token": raw_token, "new_password": pwd})
            return r.status_code

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(_attempt_reset, "ConcurrentPassA1!")
            f2 = pool.submit(_attempt_reset, "ConcurrentPassB1!")
            codes = sorted([f1.result(), f2.result()])

        self.assertEqual(codes, [200, 400])

    def test_04_session_revoked_and_new_login_works_after_password_reset(self):
        # Pre-reset bearer token accesses protected profile
        pre_me = self.client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {self.initial_token}"})
        self.assertEqual(pre_me.status_code, 200)

        _, raw_token = self._issue_token_via_forgot_password(self.email)
        new_pwd = "RotatedStrongPass99!"
        reset_res = self.client.post(
            "/api/v1/auth/reset-password",
            json={"token": raw_token, "new_password": new_pwd},
        )
        self.assertEqual(reset_res.status_code, 200)

        # Existing bearer token is immediately rejected after password reset
        post_me = self.client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {self.initial_token}"})
        self.assertEqual(post_me.status_code, 401)

        # Old password login fails
        old_login = self.client.post(
            "/api/v1/auth/login",
            json={"email": self.email.upper(), "password": self.password},
        )
        self.assertEqual(old_login.status_code, 401)

        # New password login with normalized mixed-case email succeeds and returns valid active JWT
        new_login = self.client.post(
            "/api/v1/auth/login",
            json={"email": self.email.upper(), "password": new_pwd},
        )
        self.assertEqual(new_login.status_code, 200)
        new_jwt = new_login.json()["access_token"]
        me_after = self.client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {new_jwt}"})
        self.assertEqual(me_after.status_code, 200)
        self.assertEqual(me_after.json()["id"], self.user_id)

    def test_05_account_enumeration_and_smtp_unavailable_indistinguishable(self):
        # 1. SMTP unconfigured -> identical DELIVERY_UNAVAILABLE for registered and unknown email
        with patch("main.is_smtp_configured", return_value=False):
            r1 = self.client.post("/api/v1/auth/forgot-password", json={"email": self.email})
            r2 = self.client.post("/api/v1/auth/forgot-password", json={"email": "unknown_999@geopulse.test"})
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r1.json(), r2.json())
        self.assertEqual(r1.json()["status"], "DELIVERY_UNAVAILABLE")
        self.assertFalse(r1.json()["email_sent"])

        # 2. SMTP configured -> identical REQUEST_ACCEPTED body for registered vs unregistered email
        rate_limiter._requests.clear()
        with patch("main.is_smtp_configured", return_value=True), patch(
            "main.send_password_reset_email", return_value=(True, None)
        ):
            r_reg = self.client.post("/api/v1/auth/forgot-password", json={"email": self.email})
            r_unk = self.client.post("/api/v1/auth/forgot-password", json={"email": "nobody_404@geopulse.test"})
        self.assertEqual(r_reg.status_code, 200)
        self.assertEqual(r_unk.status_code, 200)
        self.assertEqual(r_reg.json(), r_unk.json())
        self.assertEqual(r_reg.json()["status"], "REQUEST_ACCEPTED")

    def test_06_weak_passwords_rejected_consistently(self):
        _, raw_token = self._issue_token_via_forgot_password(self.email)
        common_weak = ["password", "123456", "12345678", "abcdefg"]
        for bad_pwd in common_weak:
            r_reg = self.client.post(
                "/api/v1/auth/register",
                json={
                    "email": f"weak_{uuid.uuid4().hex[:6]}@geopulse.test",
                    "password": bad_pwd,
                    "full_name": "Weak Test",
                },
            )
            self.assertEqual(r_reg.status_code, 400, f"Weak password unexpectedly accepted on register: {bad_pwd}")

            r_reset = self.client.post(
                "/api/v1/auth/reset-password",
                json={"token": raw_token, "new_password": bad_pwd},
            )
            self.assertEqual(r_reset.status_code, 400, f"Weak password unexpectedly accepted on reset: {bad_pwd}")

        # Email username inside password must be rejected consistently for both register and reset
        reg_prefix = f"weakuser.{uuid.uuid4().hex[:4]}"
        r_reg_self = self.client.post(
            "/api/v1/auth/register",
            json={
                "email": f"{reg_prefix}@geopulse.test",
                "password": f"{reg_prefix}99!",
                "full_name": "Weak Test",
            },
        )
        self.assertEqual(r_reg_self.status_code, 400)

        r_reset_self = self.client.post(
            "/api/v1/auth/reset-password",
            json={"token": raw_token, "new_password": f"{self.email.split('@')[0]}1!"},
        )
        self.assertEqual(r_reset_self.status_code, 400)


if __name__ == "__main__":
    unittest.main()
