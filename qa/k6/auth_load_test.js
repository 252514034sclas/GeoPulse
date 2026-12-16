import http from "k6/http";
import { check, sleep } from "k6";
import { Trend } from "k6/metrics";

const BASE_URL = (__ENV.BASE_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
const loginDuration = new Trend("geopulse_login_ms", true);

// Deliberately controlled VUs and iterations to measure auth latency + verify sliding-window rate-limiter behavior safely.
export const options = {
  vus: Number(__ENV.K6_AUTH_VUS || 3),
  iterations: Number(__ENV.K6_AUTH_ITERS || 9),
  thresholds: {
    http_req_duration: ["p(95)<1500"],
  },
};

export function setup() {
  const email = `k6_auth_${Date.now()}@geopulse.test`;
  const password = "GeoPulseAuthK6!2026";
  const reg = http.post(
    `${BASE_URL}/api/v1/auth/register`,
    JSON.stringify({ email, full_name: "Auth Bench Farmer", password }),
    { headers: { "Content-Type": "application/json" } }
  );
  check(reg, { "auth setup register 200": (r) => r.status === 200 });
  return { email, password };
}

export default function (data) {
  const res = http.post(
    `${BASE_URL}/api/v1/auth/login`,
    JSON.stringify({ email: data.email, password: data.password }),
    { headers: { "Content-Type": "application/json" } }
  );
  loginDuration.add(res.timings.duration);
  check(res, {
    "login returns 200 or rate-limit 429": (r) => r.status === 200 || r.status === 429,
  });
  sleep(0.2);
}
