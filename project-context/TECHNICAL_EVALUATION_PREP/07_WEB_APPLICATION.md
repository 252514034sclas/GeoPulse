# 07 — Web Application (`web/`) Architecture & Responsive Design

---

## 1. Tech Stack & Code Organization ([`web/`](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/web))

- **Framework:** React `19.0.0`, TypeScript `~5.7.2`, React Router `7.1.5`, TanStack Query `5.66.0`
- **Build & Tooling:** Vite `6.1.0`, Tailwind CSS `3.4.17`, Lucide icons `0.475.0`, Recharts `2.15.1`, MapLibre GL `5.1.0`, Axios `1.7.9`, Vitest `3.0.5`
- **Architecture Pattern:** `23` source files organized cleanly under `src/` (`App.tsx`, `api/client.ts`, `context/AuthContext.tsx`, `types/api.ts`, `components/` [5 reusable UI modules], `pages/` [9 route modules], `test/`).

---

## 2. Routing, Lazy Loading & Production Chunk Splitting

- **Public Routes (eagerly loaded from `AuthPages.tsx`):** `/login`, `/register`, `/forgot-password`.
- **Protected Routes (`<ProtectedRoute>`, wrapped in `React.lazy(...)` + `<Suspense>`):**
  - `/dashboard` (`DashboardPage.tsx`): Zero-field 2-step onboarding + Quick-Start parcel creation OR active farm hero, urgent spray/alert/suitability banners, 4 KPI cards, market highlights, today's tasks.
  - `/fields` (`FieldsPage.tsx`): Interactive MapLibre map (`Satellite View`, `Hybrid`, `Road Map`), corner-drawing mode vs manual coordinate entry, pre-save land validation (`<LandValidationCard />`), field CRUD + inline edit modal, spatial point-in-polygon check, and `.geojson` file download.
  - `/weather` (`WeatherPage.tsx`): Live current weather, hourly forecast bars + mobile summary pills, 7-day forecast cards, spray safety window, and seed sowing calculator.
  - `/irrigation` (`IrrigationSoilPage.tsx`): Root-zone moisture hierarchy badge, drip/sprinkler/flood FAO-56 water calculator, `RecommendationCard`, and Farmer Field Observation log (`soil_moisture`, `soil_sensor`, etc.).
  - `/satellite` (`SatelliteYieldPage.tsx`): Crop greenness (NDVI) / leaf water (NDWI) status, ICAR/TNAU yield scenario range, Recharts time-series + non-hover latest readout cards, and Copernicus/Bhoonidhi multi-source selector breakdown.
  - `/nutrition-market` (`NutritionMarketPage.tsx`): Urea/DAP/MOP calculator (with optional Soil Test N-P-K inputs), live/historical mandi price cards on mobile (`md:hidden`) and structured table on desktop (`hidden md:block`), and Farm Expense ledger.
  - `/advisory` (`AdvisoryPage.tsx`): Natural-language Agronomist Q&A + Quick Soil Check buttons, ICAR/TNAU variety/IPM knowledge guide, and Farmer Task to-do manager + Kisan Call Center `1800-180-1551` link.
  - `/notifications` (`NotificationsSettingsPages.tsx`): Filterable alert feed, `"Check My Fields Now"` (`/notifications/evaluate`), EN/TA messages, quiet hours/category preferences, and foreground browser alert permission toggle.
  - `/settings` (`NotificationsSettingsPages.tsx`): Farmer profile editor (`PUT /api/v1/auth/me`), EN/TA & Light/Dark toggles, GeoJSON export, Kisan Helpline, and Sign Out.
- **`vite.config.ts` Chunking:** Splits `vendor-maplibre` (`~1.05 MB` JS + CSS imported only inside `FieldMapLibre.tsx`), `vendor-charts`, `vendor-query`, and `vendor-react`, keeping initial login/dashboard loads fast on rural mobile networks.

---

## 3. Shared API Client, Auth Persistence & Error Recovery

- **`api/client.ts`:**
  - `apiClient` attaches `Authorization: Bearer <token>` from `localStorage` (`geopulse_token`).
  - **Response Interceptor:** On `HTTP 401`, clears `geopulse_token` & `geopulse_selected_field_id` and fires a global `"geopulse:unauthorized"` event so `AuthContext` redirects cleanly to `/login`.
  - `extractLandValidation(err)` extracts nested FastAPI `422` `{ detail: { code, message, validation } }` payloads into typed `LandValidationResponse` objects; `extractApiError` formats network/offline messages cleanly without crashing.
- **`context/AuthContext.tsx`:**
  - Hydrates farmer profile on reload (`GET /api/v1/auth/me`), persists EN/TA language (`geopulse_language`) and Dark Mode (`geopulse_theme`), enforces per-user `selectedFieldId` cleanup on logout (`POST /api/v1/auth/logout`), and tracks `online`/`offline` events via TanStack Query `onlineManager`.

---

## 4. MapLibre (`FieldMapLibre.tsx`) — Satellite, Hybrid & OSM

- Supports **`BasemapMode = "satellite" | "hybrid" | "osm"`**:
  - **Satellite View:** Esri `World_Imagery`.
  - **Hybrid:** Composes 3 raster layers (`World_Imagery` + `Reference/World_Transportation` roads + `Reference/World_Boundaries_and_Places` village/town labels).
  - **Road Map:** Standard `tile.openstreetmap.org`.
- Uses live `latestGeoRef`, `latestDrawnRef`, and `style.load` listeners (`map.getStyle()` guard) so saved green parcel boundaries (`gp-fields`) and drawn yellow vertices (`gp-draw`) persist seamlessly across every basemap toggle.
- **Touch Safety (`320px+`):** Separates **`Marking Corners (N)`** vs **`Pan & Zoom Only`** mode and places zoom `+`/`-` and `Center` controls in a responsive external toolbar so farmers never accidentally place stray polygon corners while panning on small touchscreens.

---

## 5. Mobile-First Responsive Layout & Nginx Serving

- **`Layout.tsx`:**
  - **Desktop (`>= 1024px / lg`):** Fixed `256px` dark pine sidebar (`7` links + unread badge) + main content container (`max-w-7xl`).
  - **Mobile (`< 1024px`):** Fixed bottom quick-nav (`5` primary items: `Home`, `My Fields`, `Advice`, `Weather`, `Alerts`) respecting `env(safe-area-inset-bottom)` (`pb-safe`), slide-over drawer for `Market` & `Profile`, and dedicated mobile second header row for the active-field `<select>` (`min-w-0` + zero control overlap down to `320×640`).
- **`web/nginx.conf`:** Serves static SPA assets (`/usr/share/nginx/html`), caches hashed `/assets/*` (`1y, immutable`), disables HTML caching, adds security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`), proxies `/api/` and `/health` to `http://127.0.0.1:8000`, and falls back to `/index.html` for React Router routes.
- **Honest Web Limitations:** No background Web Push (`VAPID` / Service Worker) exists yet—only foreground browser `Notification` API alerts—and no `Dockerfile` or Web GitHub Actions CI job currently exists in the repository.
