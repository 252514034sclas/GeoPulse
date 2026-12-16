import http from "k6/http";
import { check, group, sleep } from "k6";
import { Trend, Rate } from "k6/metrics";

const BASE_URL = (__ENV.BASE_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
const TARGET_VUS = Number(__ENV.K6_VUS || 8);

const dashboardDuration = new Trend("geopulse_dashboard_ms", true);
const fieldsDuration = new Trend("geopulse_fields_ms", true);
const satelliteHistoryDuration = new Trend("geopulse_satellite_history_ms", true);
const mlRegistryDuration = new Trend("geopulse_ml_registry_ms", true);
const apiErrorRate = new Rate("geopulse_api_errors");

export const options = {
  stages: [
    { duration: __ENV.K6_RAMP_UP || "4s", target: TARGET_VUS },
    { duration: __ENV.K6_HOLD || "12s", target: TARGET_VUS },
    { duration: __ENV.K6_RAMP_DOWN || "3s", target: 0 },
  ],
  thresholds: {
    http_req_failed: ["rate<0.02"],
    http_req_duration: ["p(95)<2500"],
    geopulse_dashboard_ms: ["p(95)<3000"],
    geopulse_fields_ms: ["p(95)<1000"],
    geopulse_ml_registry_ms: ["p(95)<1000"],
  },
};

export function setup() {
  let token = "";
  let email = __ENV.K6_EMAIL || "";
  let password = __ENV.K6_PASSWORD || "GeoPulseK6Load2026!";

  if (email) {
    const loginRes = http.post(
      `${BASE_URL}/api/v1/auth/login`,
      JSON.stringify({ email, password }),
      { headers: { "Content-Type": "application/json" } }
    );
    check(loginRes, { "k6 setup login 200": (r) => r.status === 200 });
    token = loginRes.json("access_token");
  } else {
    const unique = `${Date.now()}_${Math.floor(Math.random() * 10000)}`;
    email = `k6_load_${unique}@geopulse.test`;
    const regRes = http.post(
      `${BASE_URL}/api/v1/auth/register`,
      JSON.stringify({
        email,
        full_name: "k6 Load Farmer",
        farm_name: "Cauvery Benchmark Farm",
        password,
        preferred_language: "en",
      }),
      { headers: { "Content-Type": "application/json" } }
    );
    check(regRes, { "k6 setup register 200": (r) => r.status === 200 });
    token = regRes.json("access_token");
  }
  const authHeaders = {
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
    },
  };

  // Hit dashboard once in setup() so dashboard latency is verified without flooding Open-Meteo.
  const dashSetup = http.get(`${BASE_URL}/api/v1/dashboard`, authHeaders);
  dashboardDuration.add(dashSetup.timings.duration);
  check(dashSetup, { "k6 setup dashboard 200": (r) => r.status === 200 });

  let fieldId = __ENV.K6_FIELD_ID || null;
  if (!fieldId) {
    const fRes = http.get(`${BASE_URL}/api/v1/fields`, authHeaders);
    const body = fRes.json();
    if (Array.isArray(body) && body.length > 0 && body[0].id) {
      fieldId = String(body[0].id);
    }
  }

  return { token, email, password, fieldId };
}

export default function (data) {
  const authHeaders = {
    headers: {
      Authorization: `Bearer ${data.token}`,
      "Content-Type": "application/json",
    },
  };

  group("health_and_governance", () => {
    const h = http.get(`${BASE_URL}/health`);
    const okH = check(h, { "health 200": (r) => r.status === 200 });
    apiErrorRate.add(!okH);

    const reg = http.get(`${BASE_URL}/api/v1/ml/registry`);
    mlRegistryDuration.add(reg.timings.duration);
    const okR = check(reg, {
      "ml registry 200": (r) => r.status === 200,
      "has 17 registered entries": (r) => Number(r.json("total_registered_entries") || 0) >= 17,
    });
    apiErrorRate.add(!okR);
  });

  group("fields_and_notifications", () => {
    const f = http.get(`${BASE_URL}/api/v1/fields`, authHeaders);
    fieldsDuration.add(f.timings.duration);
    const okF = check(f, { "fields 200": (r) => r.status === 200 });
    apiErrorRate.add(!okF);

    const g = http.get(`${BASE_URL}/api/v1/fields/geojson`, authHeaders);
    check(g, { "geojson 200": (r) => r.status === 200 });

    const tasks = http.get(`${BASE_URL}/api/v1/advisory/tasks`, authHeaders);
    check(tasks, { "advisory tasks 200": (r) => r.status === 200 });

    const deliveries = http.get(`${BASE_URL}/api/v1/notifications/deliveries`, authHeaders);
    check(deliveries, { "notification deliveries 200": (r) => r.status === 200 });
  });

  group("intelligence_and_satellite_cached", () => {
    const mkt = http.get(`${BASE_URL}/api/v1/intelligence/market-guidance?commodity=Paddy`, authHeaders);
    check(mkt, { "market guidance 200": (r) => r.status === 200 });

    if (data.fieldId) {
      const sh = http.get(`${BASE_URL}/api/v1/satellite/history/${data.fieldId}`, authHeaders);
      satelliteHistoryDuration.add(sh.timings.duration);
      check(sh, { "satellite history 200": (r) => r.status === 200 });
    }
  });

  sleep(0.3);
}
