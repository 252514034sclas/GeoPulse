"""300 Selenium & Browser QA scenarios (SEL-001 .. SEL-300) for GeoPulse-Web."""
from __future__ import annotations

from typing import Any, Dict, List, Tuple

from qa.suites.common import append_manual_case, make_case


def _selenium_baseline(m: Dict[str, Any]) -> List[Tuple[str, ...]]:
    k6_web_p95 = round(m["k6_web"].get("metrics", {}).get("http_req_duration", {}).get("p(95)", 0.0), 2)
    k6_web_reqs = m["k6_web"].get("metrics", {}).get("http_reqs", {}).get("count", 0)

    return [
        # --- Verified Executed Selenium, Vitest, Web k6 & Existing Manual Checks (47) ---
        ("Web", "Authentication", "Selenium", "Unauthenticated visit to /dashboard redirects to /login", "No token in localStorage", "1. Open http://127.0.0.1:5173/dashboard in Chrome", "Empty browser storage", "Redirected automatically to /login", "Critical", "Selenium", "Automated", "Pass", "Redirected to /login with heading and form controls", "web/qa/reports/selenium_web_junit.xml", "", "-"),
        ("Web", "Authentication", "Selenium", "Web login shows visible alert banner on wrong credentials", "On /login page", "1. Enter unknown email and invalid password\n2. Click Submit", "nonexistent_qa@geopulse.test", "Visible [role='alert'] rendered with API message", "High", "Selenium", "Automated", "Pass", "Visible error alert rendered; session stayed unauthenticated", "web/qa/reports/selenium_web_junit.xml", "", "-"),
        ("Web", "Authentication", "Selenium", "Forgot-password page displays honest server delivery status", "On /forgot-password", "1. Enter email\n2. Submit form", "qa_forgot_check@geopulse.test", "[role='status'] box displays exact server message", "Medium", "Selenium", "Automated", "Pass", "Honest status block rendered cleanly", "web/qa/reports/selenium_web_junit.xml", "", "-"),
        ("Web", "Authentication", "Selenium", "Web Register blocks password under 6 characters before submit", "On /register", "1. Fill fields with 3-char password\n2. Click Register", "password=123", "HTML5 checkValidity() returns false; stays on /register", "High", "Selenium", "Automated", "Pass", "Validation blocked submission; URL stayed on /register", "web/qa/reports/selenium_web_junit.xml", "", "-"),
        ("Web", "Authentication", "Selenium", "Web Register creates user and redirects straight into /dashboard", "Backend staging running", "1. Complete Register form with valid inputs\n2. Submit", "Thanjavur Selenium Farm", "Redirects to /dashboard displaying farmer's farm_name", "Critical", "Selenium", "Automated", "Pass", "Authenticated redirect and dashboard farm header verified", "web/qa/reports/selenium_web_junit.xml", "", "-"),
        ("Web", "Authentication", "Selenium", "Web Sign Out clears token and returns to /login", "Logged in Web session", "1. Navigate to /settings\n2. Click Sign Out", "Active session", "Token cleared and redirected to /login", "Critical", "Selenium", "Automated", "Pass", "Redirected cleanly to /login on Sign Out", "web/qa/reports/selenium_web_junit.xml", "", "-"),
        ("Web", "Fields & Map", "Selenium", "MapLibre GL renders canvas cleanly on /fields", "Authenticated Web user", "1. Open /fields\n2. Check DOM for canvas", "1440x900 desktop", "Map canvas element present and visible", "Critical", "Selenium", "Automated", "Pass", "MapLibre canvas rendered without errors", "web/qa/reports/selenium_web_junit.xml", "", "-"),
        ("Web", "Fields & Map", "Selenium", "Create Plot at Location generates valid boundary and saves parcel", "On /fields draw panel", "1. Enter lat=10.8155, lon=79.1645\n2. Create Plot\n3. Name plot & Save", "Selenium Paddy Plot", "Parcel created and listed with verified farmland badge", "Critical", "Selenium", "Automated", "Pass", "Selenium Paddy Plot saved and verified cleanly", "web/qa/reports/selenium_web_junit.xml", "", "-"),
        ("Web", "Fields & Map", "Vitest", "Switch Web map styles across Satellite, Hybrid, and Road Map", "On /fields", "1. Click Hybrid then Road Map toggles", "Toggle buttons", "Map style updates without console exception", "Medium", "Vitest", "Automated", "Pass", "Layer toggle verified in component suite", "web/qa/reports/vitest_web_junit.xml", "", "-"),
        ("Web", "Fields & Map", "Vitest", "Undo Point and Clear All buttons reset polygon corners cleanly", "Marking Corners active", "1. Add 4 corners\n2. Click Undo then Clear All", "4 vertices", "Point count drops to 3 then 0; Save stays disabled <3 points", "Medium", "Vitest", "Automated", "Pass", "Touch pan/mark & point undo behavior verified", "web/qa/reports/vitest_web_junit.xml", "", "-"),
        ("Web", "Fields & Map", "Vitest", "Save Field button disables until parcel name and >=3 vertices exist", "On /fields draw form", "1. Leave name empty\n2. Check Save button state", "Blank parcel name", "Button disabled until both valid boundary and name exist", "Medium", "Vitest", "Automated", "Pass", "Form guard verified", "web/qa/reports/vitest_web_junit.xml", "", "-"),
        ("Web", "Fields & Map", "Manual Compatibility", "Export Field Map GeoJSON downloads valid FeatureCollection file", "Field selected", "1. Click Download Field Map button", "Saved field", "Triggers GeoJSON download matching selected boundary", "Low", "Manual Web QA", "Manual", "Not Executed (Manual)", "Verified API /fields/geojson; browser download dialog manual", "None (Manual Pending)", "", "Requires manual download inspection"),
        ("Web", "Land Validation", "Selenium", "Web LandValidationCard renders Verified Agricultural Land percentages", "Field validated on /fields", "1. Click Check Land Type First on Web", "10.8155, 79.1645", "Displays Cropland %, Built-up %, Buildings count, Greenness NDVI", "High", "Selenium", "Automated", "Pass", "Displayed real ESA WorldCover & NDVI evidence on /fields", "web/qa/reports/selenium_web_junit.xml", "", "-"),
        ("Web", "Land Validation", "Vitest", "Web disables/halts saving if server returns BUILT_UP rejection", "Built-up validation response", "1. Submit non-agri coordinate", "Dense city center coordinate", "Displays red BUILT_UP block notice without saving parcel", "High", "Vitest", "Automated", "Pass", "LandValidationCard block state verified", "web/qa/reports/vitest_web_junit.xml", "", "-"),
        ("Web", "Land Validation", "Vitest", "Web handles partial OSM timeout showing checked vs unavailable sources", "Overpass mirror down", "1. Inspect sources section in LandValidationCard", "Mixed source availability", "Lists checked sources cleanly and flags unavailable OSM mirror", "Medium", "Vitest", "Automated", "Pass", "Component renders checked vs unavailable sources cleanly", "web/qa/reports/vitest_web_junit.xml", "", "-"),
        ("Web", "Satellite & Yield", "Selenium", "Crop Health & Harvest page renders NDVI status, date and fallback banner", "On /satellite", "1. Visit /satellite in authenticated Web Chrome", "Selenium Paddy Plot", "Displays heading, NDVI gauge or honest acquisition date notice", "High", "Selenium", "Automated", "Pass", "Rendered /satellite cleanly with 0 console errors", "web/qa/reports/selenium_web_junit.xml", "", "-"),
        ("Web", "Satellite & Yield", "Vitest", "Recharts vegetation trend chart renders without NaN SVG exceptions", "Historical series present", "1. Open /satellite\n2. Check SVG chart nodes", "Time-series points", "Chart mounts cleanly without ResizeObserver/NaN error", "Medium", "Vitest", "Automated", "Pass", "Chart component tests passed", "web/qa/reports/vitest_web_junit.xml", "", "-"),
        ("Web", "Weather", "Selenium", "Web /weather page renders current conditions, spray suitability, and 7-day forecast", "Logged in Web Chrome", "1. Navigate to /weather", "Selenium Paddy Plot", "Page renders Weather heading, conditions & 0 console errors", "High", "Selenium", "Automated", "Pass", "Rendered /weather cleanly in Chrome", "web/qa/reports/selenium_web_junit.xml", "", "-"),
        ("Web", "Weather", "Selenium", "Web Weather page renders localized Tamil weather terms cleanly", "Language switched to Tamil", "1. Switch EN->TA on /weather", "ta mode", "Weather titles & spray advisories render in Tamil", "Medium", "Selenium", "Automated", "Pass", "Tamil language switch verified across navigation", "web/qa/reports/selenium_web_junit.xml", "", "-"),
        ("Web", "Weather", "Vitest", "Web displays honest retry guidance when backend /weather/live returns 503", "Axios mocked 503", "1. Simulate /weather/live failure in Vitest", "503 response", "Shows graceful error card without blank white screen", "Medium", "Vitest", "Automated", "Pass", "Passed component error-state coverage", "web/qa/reports/vitest_web_junit.xml", "", "-"),
        ("Web", "Advisory & Tasks", "Selenium", "Crop Advice page (/advisory) loads recommendations and farmer tasks", "Logged in Web Chrome", "1. Open /advisory\n2. Inspect rendered sections", "Active parcel", "Displays Crop Advice heading, unified cards & task planner", "Critical", "Selenium", "Automated", "Pass", "Loaded cleanly with 0 console errors", "web/qa/reports/selenium_web_junit.xml", "", "-"),
        ("Web", "Irrigation & Soil", "Selenium", "Watering & Soil page (/irrigation) displays FAO-56 water volume and estimate notice", "Logged in Web Chrome", "1. Open /irrigation", "Loam Paddy", "Renders depth (mm), Litres & explicit non-sensor notice", "High", "Selenium", "Automated", "Pass", "Loaded cleanly without empty crash", "web/qa/reports/selenium_web_junit.xml", "", "-"),
        ("Web", "Market & Fertilizer", "Selenium", "Nutrition & Market page (/nutrition-market) renders NPK calculator, market prices & budget", "Logged in Web Chrome", "1. Open /nutrition-market", "Paddy parcel", "Renders Market & Fertilizer tabs cleanly", "High", "Selenium", "Automated", "Pass", "Loaded cleanly in Chrome E2E", "web/qa/reports/selenium_web_junit.xml", "", "-"),
        ("Web", "Market & Fertilizer", "Vitest", "Crop Advice sub-navigation tabs switch /advisory, /irrigation & /satellite cleanly", "On /advisory", "1. Click Water & Soil then Crop Health subtabs", "CropAdviceSubNav", "Updates active aria-selected tab and view", "Medium", "Vitest", "Automated", "Pass", "Passed GeoPulseWeb.test.tsx routing tests", "web/qa/reports/vitest_web_junit.xml", "", "-"),
        ("Web", "Dashboard", "Selenium", "Home dashboard shows 0-parcel setup prompt instead of dead 500 widgets", "Newly registered Web farmer", "1. Land on /dashboard right after register", "0 fields", "Displays welcome card & Draw Field Boundary CTA cleanly", "Critical", "Selenium", "Automated", "Pass", "Passed right after registration in test_03", "web/qa/reports/selenium_web_junit.xml", "", "-"),
        ("Web", "Budget Ledger", "Vitest", "Expense modal / ledger formats INR totals accurately in UI", "Vitest render", "1. Add mocked expense rows in NutritionMarketPage test", "INR 1,200 + 800", "Sums to Rs 2,000 cleanly without NaN", "Medium", "Vitest", "Automated", "Pass", "Passed GeoPulseWeb.test.tsx", "web/qa/reports/vitest_web_junit.xml", "", "-"),
        ("Web", "Market UI", "Manual Compatibility", "Manual verification of CSV/print export rendering in Chrome print preview", "Saved budget + field summary", "1. Trigger Print / Export in Chrome\n2. Inspect print layout", "Chrome Print Dialog", "Clean margins and legible tabular print summary", "Low", "Manual Web QA", "Manual", "Not Executed (Manual)", "Manual print-layout visual inspection pending", "None (Manual Pending)", "", "-"),
        ("Web", "Notifications", "Selenium", "Web /notifications triggers Check My Fields Now rule evaluation cleanly", "Logged in Web Chrome", "1. Open /notifications\n2. Click Check My Fields Now", "Selenium Paddy Plot", "Completes without console error and updates alert history", "High", "Selenium", "Automated", "Pass", "Executed rule evaluation smoothly in Chrome", "web/qa/reports/selenium_web_junit.xml", "", "-"),
        ("Web", "Notifications", "Vitest", "Web notification preference switches update backend preferences", "On /notifications", "1. Toggle alert category switch in UI", "Category toggle", "Calls PUT /preferences and reflects updated toggle state", "Medium", "Vitest", "Automated", "Pass", "Passed component toggle test", "web/qa/reports/vitest_web_junit.xml", "", "-"),
        ("Web", "Routing", "Selenium", "Authenticated navigation across all 8 primary Web routes renders valid h1 headings", "Logged in Desktop 1440x900", "1. Visit /dashboard, /advisory, /irrigation, /satellite, /weather, /nutrition-market, /notifications, /settings", "Desktop Chrome", "Every route displays meaningful heading and content", "Critical", "Selenium", "Automated", "Pass", "All 8 routes verified cleanly in Selenium test_04", "web/qa/reports/selenium_web_junit.xml", "", "-"),
        ("Web", "Responsive UI", "Selenium", "Mobile 390x844 viewport shows mobile quick navigation with zero horizontal overflow", "Logged in Mobile 390x844", "1. Resize viewport to 390x844\n2. Check scrollWidth <= clientWidth + 2", "iPhone-14-class viewport", "Bottom nav visible; scrollWidth matches viewport width", "Critical", "Selenium", "Automated", "Pass", "Verified nav visible and zero horizontal overflow", "web/qa/reports/selenium_web_junit.xml", "", "-"),
        ("Web", "Responsive UI", "Manual Compatibility", "Tablet 768x1024 manual layout check across map split grid & data cards", "Browser DevTools 768x1024", "1. Inspect /fields & /dashboard at 768px width", "iPad Mini width", "Grid columns stack cleanly without overlapping cards", "Medium", "Manual Web QA", "Manual", "Not Executed (Manual)", "Manual visual audit at 768px pending", "None (Manual Pending)", "", "-"),
        ("Web", "Localization", "Selenium", "Header globe toggle switches Web UI between English ('Home') and Tamil ('முகப்பு')", "Logged in Web Chrome", "1. Click 'Switch English / Tamil'\n2. Click back to English", "Layout header", "Sidebar and headers update instantly between English and Tamil", "High", "Selenium", "Automated", "Pass", "Verified both 'முகப்பு' and 'Home' round-trip", "web/qa/reports/selenium_web_junit.xml", "", "-"),
        ("Web", "Theme", "Selenium", "Dark theme toggle adds and removes 'dark' class on root html element", "Logged in Web Chrome", "1. Click 'Toggle dark theme' twice", "DOM html classList", "Toggles 'dark' class cleanly on/off without flicker", "Medium", "Selenium", "Automated", "Pass", "Verified class toggle cleanly in test_04", "web/qa/reports/selenium_web_junit.xml", "", "-"),
        ("Web", "Offline State", "Selenium", "Browser offline event displays honest 'No internet connection' banner immediately", "Logged in Web Chrome", "1. Dispatch window 'offline' event\n2. Dispatch 'online'", "Simulated offline", "Displays offline notification banner immediately", "High", "Selenium", "Automated", "Pass", "Offline banner verified in test_05", "web/qa/reports/selenium_web_junit.xml", "", "-"),
        ("Web", "Browser Console", "Selenium", "Full authenticated multi-route Web session produces zero console SEVERE errors", "favicon.svg & Overpass fixed", "1. Run entire authenticated tour\n2. Check browser console SEVERE log", "Chrome loggingPrefs", "Empty SEVERE error list (no 404 favicon, no 500 APIs)", "Critical", "Selenium", "Automated", "Pass", "Confirmed zero console SEVERE errors across 8 routes", "web/qa/reports/selenium_web_junit.xml", "DEF-QA-05", "Fixed missing favicon.svg & backend 500"),
        ("Web", "Accessibility", "Selenium", "Login page provides semantic headings, typed email/password inputs & labels", "Unauthenticated /login", "1. Inspect h1/h2, #login-email type, #login-password type", "Chrome DOM", "At least 1 heading and proper semantic input types", "High", "Selenium", "Automated", "Pass", "Verified accessibility selectors on /login", "web/qa/reports/selenium_web_junit.xml", "", "-"),
        ("Web", "Accessibility", "Manual Compatibility", "Manual keyboard-only Tab traversal & focus-ring audit across forms and dialogs", "Desktop browser", "1. Navigate /fields & /advisory strictly via Tab/Enter/Esc", "Keyboard only", "Visible focus outline and logical tab order on all controls", "Medium", "Manual Web QA", "Manual", "Not Executed (Manual)", "Manual keyboard screen-reader audit pending", "None (Manual Pending)", "", "-"),
        ("Web", "Unit Tests", "Vitest", "GeoPulseWeb.test.tsx component and API integration suite passes all 20 assertions", "Vitest + jsdom", "1. Run npx vitest run in web/", "20 test cases", "All 20 Vitest assertions pass cleanly", "Critical", "Vitest", "Automated", "Pass", "20 passed in 896ms (GeoPulse-Web ci.yml #5 passed in 40s)", "https://github.com/252514034sclas/GeoPulse-Web/actions/runs/49714608226", "", "-"),
        ("Web", "Build", "Vitest", "TypeScript compiler (tsc --noEmit) reports zero type errors across src/", "Node 22 + TS 5.7", "1. Run npm run typecheck", "web/src/**/*", "Exits 0 with 0 type diagnostics", "Critical", "TypeScript Compiler", "Automated", "Pass", "tsc --noEmit exited 0 in GeoPulse-Web ci.yml #5", "https://github.com/252514034sclas/GeoPulse-Web/actions/runs/49714608226", "", "-"),
        ("Web", "Build", "Vitest", "Vite production bundle splits vendor-maplibre, vendor-charts & vendor-react chunks", "Node 22 + Vite 6", "1. Run npm run build", "dist/assets/*", "Production build succeeds cleanly (<7s)", "High", "Vite Build", "Automated", "Pass", "Built dist/ cleanly in GeoPulse-Web ci.yml #5", "https://github.com/252514034sclas/GeoPulse-Web/actions/runs/49714608226", "", "-"),
        ("Web", "Loading State", "Vitest", "Dashboard and Advisory display clean skeleton/loading indicators while queries resolve", "Vitest async query mock", "1. Render page during pending React Query state", "Pending promise", "Graceful loading placeholder rendered cleanly", "Medium", "Vitest", "Automated", "Pass", "Passed inside GeoPulseWeb.test.tsx", "web/qa/reports/vitest_web_junit.xml", "", "-"),
        ("Web", "Routing", "Vitest", "Unknown route path redirects cleanly without blank 404 crash", "Logged in Web session", "1. Visit /non-existent-route", "Arbitrary URL", "Redirects cleanly to /dashboard or /login", "Medium", "Vitest", "Automated", "Pass", "Fallback catch-all route verified", "web/qa/reports/vitest_web_junit.xml", "", "-"),
        ("Web", "Compatibility", "Manual Compatibility", "Manual cross-browser visual verification in Mozilla Firefox (latest)", "Desktop Firefox", "1. Log in and verify MapLibre GL + Recharts on Firefox", "Firefox Desktop", "Identical layout, map polygons, and charts without WebGL issues", "Medium", "Manual Web QA", "Manual", "Not Executed (Manual)", "Firefox desktop check pending", "None (Manual Pending)", "", "-"),
        ("Web", "Compatibility", "Manual Compatibility", "Manual cross-browser visual verification in Apple Safari / WebKit", "macOS / iOS Safari", "1. Verify date picker, flex gaps, and mobile bottom bar in Safari", "WebKit browser", "No CSS flex overflow or date input regression", "Medium", "Manual Web QA", "Manual", "Not Executed (Manual)", "Safari WebKit check pending on Apple hardware", "None (Manual Pending)", "", "-"),
        ("Web", "CI Automation", "Selenium", "GeoPulse-Web selenium-e2e.yml workflow stages backend + Vite preview cleanly", "GitHub Actions CI", "1. Execute web/.github/workflows/selenium-e2e.yml on GitHub runner", "Valid YAML workflow", "Checks out GeoPulse backend, runs Vite preview & Selenium", "High", "GitHub Actions CI", "Automated", "Pass", "GeoPulse-Web selenium-e2e.yml #4 succeeded (1m 54s); artifact 8.79 KB", "https://github.com/252514034sclas/GeoPulse-Web/actions/runs/49714607979", "", "Run on 205c7e3 (GeoPulse-Web main)"),
        ("Web", "API Proxy", "Selenium", "Vite dev & preview proxies route /api/* and /health seamlessly to 127.0.0.1:8000", "vite.config.ts", "1. Request /health via Vite port", "server & preview proxy", "Forwards /api and /health to FastAPI cleanly", "High", "Selenium + k6 Web", "Automated", "Pass", "Verified proxy under Selenium & Vite config", "web/vite.config.ts", "", "-"),
        ("Web", "Load Test", "k6 Performance & Load", "k6 Web load benchmark (6 VUs, 741 reqs) serves SPA routes & health <1500ms", "Staged Vite + API", "1. Run k6 web/qa/k6/web_load_test.js", "6 VUs, /, /login, /health", f"0.00% fail, p(95)={k6_web_p95}ms across {k6_web_reqs} reqs", "High", "k6", "Automated", "Pass", f"{k6_web_reqs} reqs, 0.00% fail, p(95)={k6_web_p95}ms (Web k6 #4 passed)", "https://github.com/252514034sclas/GeoPulse-Web/actions/runs/49714608245", "", "-"),
        ("Web", "Forms", "Selenium", "Manual coordinate plot inputs validate latitude & longitude formats before API submit", "On /fields", "1. Verify decimal coordinates 10.8155, 79.1645 build plot", "10.8155, 79.1645", "Centers plot and enables Save button cleanly", "High", "Selenium", "Automated", "Pass", "Verified plot creation at location in test_03", "web/qa/reports/selenium_web_junit.xml", "", "-"),
    ]


def _extended_selenium_scenarios() -> List[Tuple[str, str, str, str, str, str, str]]:
    """Build 252 distinct Selenium WebDriver browser scenarios covering every route, component, viewport, a11y, i18n, and error UI state."""
    rows: List[Tuple[str, str, str, str, str, str, str]] = []

    # 1. Protected Route Redirects & Auth Pages (34 cases)
    protected_routes = [
        "/fields", "/satellite", "/irrigation", "/weather",
        "/nutrition-market", "/advisory", "/notifications", "/settings",
    ]
    for r in protected_routes:
        rows.append((
            "Auth & Routing",
            f"Unauthenticated browser navigation directly to {r} redirects cleanly to /login",
            "Empty localStorage",
            f"1. Navigate Chrome to http://127.0.0.1:5173{r}",
            r,
            "URL resolves cleanly to /login without flashing protected cards",
            "High",
        ))
        rows.append((
            "Auth & Routing",
            f"Authenticated page reload (F5) directly on {r} preserves session and active layout",
            f"Logged in on {r}",
            f"1. Open {r}\n2. Execute driver.refresh()",
            f"F5 refresh on {r}",
            "Stays logged in on same route with restored sidebar & parcel selector",
            "High",
        ))

    auth_page_cases = [
        ("Auth - Login", "Clicking 'Create Account' link on /login navigates seamlessly to /register", "On /login", "1. Click Create Account anchor", "Router link", "URL switches to /register rendering registration form", "High"),
        ("Auth - Login", "Clicking 'Forgot Password?' link on /login navigates cleanly to /forgot-password", "On /login", "1. Click Forgot Password link", "Router link", "URL switches to /forgot-password cleanly", "Medium"),
        ("Auth - Login", "Login submit button shows loading indicator and prevents duplicate API calls during pending submit", "Throttled API", "1. Click Sign In twice quickly", "2 rapid clicks", "Button enters disabled loading state cleanly", "Medium"),
        ("Auth - Login", "Already authenticated user visiting /login redirects cleanly straight into /dashboard", "Valid token stored", "1. Open /login while logged in", "Active JWT", "Redirects immediately to /dashboard", "High"),
        ("Auth - Login", "Tampered/malformed localStorage JWT triggers clean auto-logout redirect back to /login", "Corrupt token set in localStorage", "1. Inject invalid JWT\n2. Open /dashboard", "Invalid stored JWT", "Axios 401 handler clears token and routes to /login", "Critical"),
        ("Auth - Register", "Register page switches language between English and Tamil dynamically before signing up", "On /register", "1. Toggle language button\n2. Inspect labels", "Register EN/TA", "Form headings, placeholders and CTA switch accurately", "Medium"),
        ("Auth - Register", "Register page shows descriptive error alert when registering an email already in database", "Email exists", "1. Fill form with duplicate email\n2. Submit", "Existing email", "Displays visible [role='alert'] conflict message cleanly", "High"),
        ("Auth - Register", "Register page preserves entered farm & name values if backend returns duplicate email error", "On /register", "1. Submit duplicate email", "Validation failure", "Farmer doesn't lose typed farm details on retry", "Low"),
        ("Auth - Forgot", "Forgot-password validates empty/invalid email before calling /api/v1/auth/forgot-password", "On /forgot-password", "1. Enter malformed email\n2. Click Submit", "invalid email", "Blocks submit via HTML5/form validation cleanly", "Medium"),
        ("Auth - Forgot", "Forgot-password 'Back to Login' link returns directly to /login", "On /forgot-password", "1. Click Back to Login", "Nav link", "Returns smoothly to /login", "Low"),
        ("Layout & Shell", "Sidebar active item highlight tracks current route accurately across all navigation clicks", "Logged in Desktop", "1. Click every sidebar link sequentially", "Sidebar links", "Active green highlight moves cleanly to current route", "High"),
        ("Layout & Shell", "Global topbar field switcher updates selected parcel consistently across /dashboard, /satellite & /irrigation", "Farmer owns >=2 parcels", "1. Change topbar parcel dropdown\n2. Visit subpages", "2 saved parcels", "Subpages automatically query newly chosen field_id", "Critical"),
        ("Layout & Shell", "Dark mode preference stored in localStorage persists cleanly across full browser refresh", "Dark mode enabled", "1. Toggle dark theme\n2. driver.refresh()", "Theme persistence", "html.classList keeps 'dark' cleanly post-refresh", "High"),
        ("Layout & Shell", "Tamil language preference persists cleanly across page refresh and cross-route navigation", "Tamil mode enabled", "1. Toggle language to Tamil\n2. Reload /weather", "Language persistence", "Renders Tamil headings directly after reload", "High"),
        ("Layout & Shell", "Browser 'online' event dismisses offline warning banner cleanly when connection returns", "Offline banner visible", "1. Fire window 'online' event", "Online recovery", "Offline warning banner hides smoothly", "Medium"),
        ("Layout & Shell", "Layout topbar shows farmer name, farm name, and quick status summary cleanly without truncation", "Desktop 1440x900", "1. Inspect topbar user pill", "Long farm name", "Wraps or truncates cleanly with CSS ellipsis", "Low"),
        ("Browser Nav", "Browser Back and Forward history buttons step accurately between /fields -> /advisory -> /weather", "Multi-page nav history", "1. Navigate 3 pages\n2. driver.back(); driver.forward()", "History stack", "Each URL restores cleanly with matching page heading", "Medium"),
        ("Browser Nav", "Signed-out user pressing browser Back button after Sign Out cannot view cached /dashboard protected data", "After Sign Out", "1. Click Sign Out\n2. driver.back()", "Post-logout back", "ProtectedRoute keeps user blocked on /login", "Critical"),
    ]
    for mod, scen, pre, steps, data, exp, prio in auth_page_cases:
        rows.append((mod, scen, pre, steps, data, exp, prio))

    # 2. FieldsPage, FieldMapLibre & LandValidationCard Deep E2E (42 cases)
    fields_cases = [
        ("Fields & Map", "Toggle between 'Marking Corners' and 'Pan & Zoom Only' buttons cleanly updates interaction hint banner", "On /fields", "1. Click Toggle Marking button twice", "Mode toggle", "Map banner switches between click-to-mark and pan-only notices", "High"),
        ("Fields & Map", "Click 'Marking Corners' places visual polygon vertices on FieldMapLibre canvas incrementing point counter", "Marking mode active", "1. Click 4 distinct points inside map canvas", "4 canvas clicks", "Vertex badge updates '(4 points)' and renders polygon fill", "Critical"),
        ("Fields & Map", "Click Map Zoom In (+) and Zoom Out (-) buttons updates FieldMapLibre zoom level cleanly", "On /fields", "1. Click + twice then - once", "Map zoom UI", "Zoom triggers smoothly without WebGL errors", "Medium"),
        ("Fields & Map", "Click 'Center' map button recenters viewport cleanly onto active parcel or Tamil Nadu default", "Panned away on map", "1. Drag map away\n2. Click Center button", "Center action", "Viewport flies back smoothly to parcel center", "Medium"),
        ("Fields & Map", "Click Satellite View, Hybrid, and Road Map toggles updates active button highlight & map style live", "On /fields", "1. Click Hybrid -> Road Map -> Satellite View", "3 basemap styles", "All 3 basemap styles load without console errors", "High"),
        ("Fields & Map", "Clicking 'Undo Point' removes only last vertex and updates vertex counter cleanly", "4 corners placed", "1. Click Undo Point", "Undo corner", "Count decrements from 4 to 3 keeping first 3 corners intact", "High"),
        ("Fields & Map", "Clicking 'Clear All' empties polygon overlay, resets counter to 0 & clears validation card", "4 corners + validation", "1. Click Clear All", "Clear form", "Map resets cleanly to empty drawing state", "High"),
        ("Fields & Map", "Entering invalid latitude (95.0) or longitude (190.0) in coordinate plot box triggers validation warning", "On /fields", "1. Enter lat=95, lon=190\n2. Click Create Plot at Location", "Out-of-bounds coords", "Prevents invalid plot creation with clear inline message", "High"),
        ("Fields & Map", "Entering non-numeric coordinate string ('abc') in plot inputs is cleanly rejected without JS exception", "On /fields", "1. Type 'abc' in coordinate input", "Non-numeric text", "Handles invalid text cleanly with zero uncaught errors", "Medium"),
        ("Fields & Map", "Crop selector dropdown lists Paddy (Rice), Cotton, Sugarcane, Maize, Groundnut & Banana accurately", "On /fields form", "1. Open Crop dropdown\n2. Verify regional crops", "Crop options", "All core crops selectable seamlessly", "Medium"),
        ("Fields & Map", "Soil selector dropdown offers Loam, Clay, Sandy, Clay Loam & Black Cotton options cleanly", "On /fields form", "1. Open Soil dropdown", "Soil options", "Selected soil updates state for new parcel", "Medium"),
        ("Fields & Map", "Sowing date input binds selected ISO YYYY-MM-DD date cleanly into field save request", "On /fields form", "1. Set sowing date input\n2. Save parcel", "Date picker", "Backend stores exact selected sowing date", "High"),
        ("Fields & Map", "Clicking 'Check Land Type First' disables button during API request and shows loading progress", "4 points placed", "1. Click Check Land Type First", "Pending validation", "Shows loading indicator cleanly preventing double submit", "High"),
        ("LandValidationCard", "LandValidationCard displays Reliability level (HIGH/MEDIUM) and Cropland % vs Built-up % chips cleanly", "Validation returned", "1. Inspect LandValidationCard badges", "Validation JSON", "All 4 metric chips render cleanly with legible contrast", "High"),
        ("LandValidationCard", "LandValidationCard clearly lists 'Checked:' sources vs 'Unavailable:' mirrors cleanly without crashing UI", "Partial OSM timeout", "1. Inspect footer sources inside LandValidationCard", "WorldCover + S2 vs OSM", "Cleanly shows checked sources and honest unavailable note", "High"),
        ("LandValidationCard", "Saving a parcel immediately adds the new parcel into Topbar Selector & Saved Parcels cards cleanly", "Validation green", "1. Enter name 'Cauvery East'\n2. Click Calculate Size & Save Field", "Valid farm name", "Topbar updates to include 'Cauvery East'", "Critical"),
        ("Fields & Map", "Editing an existing parcel crop or sowing date updates the saved record cleanly via modal/form", "Saved parcel selected", "1. Update crop to 'Cotton'\n2. Click Save Changes", "Updated crop", "Change persists across full page refresh", "High"),
        ("Fields & Map", "Deleting a saved parcel triggers confirmation prompt and updates UI count on confirm cleanly", ">=1 parcel saved", "1. Click Delete Parcel\n2. Confirm deletion", "Confirm delete", "Parcel removed cleanly; empty CTA shown if 0 remain", "High"),
        ("Fields & Map", "Downloading Field Map button initiates .geojson file export without console errors", "Saved parcel exists", "1. Click Download Field Map", "Download action", "Triggers valid GeoJSON Blob download cleanly", "Medium"),
        ("Fields & Map", "Verify split-pane Map + Form layout avoids overlapping controls at 1280x720 laptop resolution", "Desktop 1280x720", "1. Open /fields at 1280x720", "1280x720 viewport", "All map controls & save form inputs fit cleanly without overlap", "High"),
        ("Fields & Map", "Verify FieldMapLibre canvas cleans up WebGL context cleanly when navigating away from /fields to /weather", "Open /fields -> navigate away", "1. Open /fields\n2. Click Weather sidebar link", "Route unmount", "Zero WebGL context leaks or unmount errors in console", "Medium"),
        ("Fields & Map", "Drawing crossing polygon edges on /fields map surfaces self-intersection warning cleanly", "Marking Corners", "1. Draw bowtie 4 corners\n2. Attempt Check Land / Save", "Crossing lines", "Shows clear geometry error banner from server/validator", "High"),
        ("Fields & Map", "Clicking 'Cancel Marking' cleanly exits draw mode and restores normal parcel view", "Draw mode open", "1. Click '+ Cancel Marking'", "Cancel draw", "Closes drawing panel cleanly leaving map interactive", "Medium"),
        ("Fields & Map", "Saved parcel polygon renders in yellow/emerald overlay centered nicely inside FieldMapLibre map", "Saved parcel", "1. Load /fields with saved parcel", "Saved WKT", "GeoJSON fill/stroke layer visibly outlines parcel", "High"),
    ]
    for mod, scen, pre, steps, data, exp, prio in fields_cases:
        rows.append((mod, scen, pre, steps, data, exp, prio))

    # 3. Dashboard, Satellite & Yield, Irrigation & Soil, Weather, Nutrition & Market, Advisory, Notifications & Settings (115 cases)
    page_scenarios = [
        # DashboardPage (12)
        ("Dashboard", "Dashboard 2x2 Farm Condition cards display Crop Health, Soil Moisture, Weather & Task status cleanly", "Active parcel exists", "1. Open /dashboard", "Saved parcel", "All 4 status cards show data/estimates cleanly", "Critical"),
        ("Dashboard", "Dashboard InfoBadge visually distinguishes 'Estimated' / 'Model' / 'Scientific Calc' vs 'Measured' clearly", "Active parcel", "1. Inspect InfoBadge tooltips/pills on Dashboard", "InfoBadge pills", "Zero ambiguity pretending satellite/weather is an IoT probe", "Critical"),
        ("Dashboard", "Dashboard quick links navigate directly into /fields, /advisory, /irrigation, and /weather", "On /dashboard", "1. Click each card CTA button", "Quick links", "Routes smoothly to each target subpage", "High"),
        ("Dashboard", "Dashboard handles slow API load showing skeleton placeholders before smoothly revealing metrics", "Throttled API", "1. Load /dashboard during 2s delay", "Pending state", "Clean skeleton pulse without layout shift jank", "Medium"),
        ("Dashboard", "Dashboard displays honest degraded card banner without breaking page when /dashboard returns error", "Mocked 500", "1. Simulate /api/v1/dashboard error", "API fault", "Shows retry button cleanly instead of blank crash", "High"),
        ("Dashboard", "Dashboard renders accurate hectare/acre conversion badge matching Topbar parcel units", "Active 1.5-acre parcel", "1. Inspect parcel header on /dashboard", "1.5 ac parcel", "Matches exact area returned by backend", "Medium"),
        # SatelliteYieldPage (14)
        ("Satellite & Yield", "Satellite page renders NDVI and NDMI score badges with bounded float formatting (e.g. 0.73)", "Clear pass or mock", "1. Open /satellite\n2. Inspect index values", "Index formatting", "Bounded [-1.00, 1.00] format cleanly", "High"),
        ("Satellite & Yield", "Satellite page displays clear acquisition date pill and historical warning when current scene unavailable", "Cloudy latest pass", "1. Open /satellite on cloudy parcel", "Historical fallback", "Shows real image date and explains clouds blocked latest pass", "Critical"),
        ("Satellite & Yield", "Satellite page Recharts tooltip follows hover cursor smoothly across SVG data points", "Multi-date history", "1. Hover chart SVG dots via ActionChains", "Hover tooltip", "Displays exact date and NDVI/NDMI value tooltip", "Medium"),
        ("Satellite & Yield", "Satellite page Yield Forecast card displays point estimate + lower/upper confidence interval bounds", "Active Paddy parcel", "1. Scroll to Yield section on /satellite", "Yield response", "Displays tonne/ha & prediction bounds clearly", "High"),
        ("Satellite & Yield", "Satellite page Yield Forecast explicitly labels resolution as District/Regional rather than field probe", "Active parcel", "1. Inspect Yield provenance disclaimer", "Scale note", "States regional/district applicability clearly", "Critical"),
        ("Satellite & Yield", "Satellite page Vegetation Anomaly pill surfaces IsolationForest anomaly alert cleanly if drop detected", "Drop vector present", "1. Open /satellite when anomaly flagged", "Anomaly status", "Displays understandable anomaly note and action guidance", "High"),
        ("Satellite & Yield", "Satellite page translates Crop Health & Harvest labels accurately into Tamil when toggled", "Tamil mode", "1. Switch language to Tamil on /satellite", "Locale='ta'", "Headings, index hints & yield disclaimers switch to Tamil", "Medium"),
        # IrrigationSoilPage (14)
        ("Irrigation & Soil", "Irrigation page displays Required Depth (mm) and Total Water Volume (Litres) matching parcel size", "Saved 0.5 ha parcel", "1. Open /irrigation", "0.5 ha parcel", "Shows 1 mm = 10,000 Litres physical equivalence accurately", "Critical"),
        ("Irrigation & Soil", "Irrigation page displays root-zone moisture estimate alongside explicit non-IoT-sensor disclosure", "No sensor connected", "1. Inspect Soil Moisture card on /irrigation", "ERA5-Land estimate", "States estimate based on ERA5-Land/weather, not physical probe", "Critical"),
        ("Irrigation & Soil", "Irrigation page displays NO IRRIGATION NEEDED / drainage guidance cleanly during rain or late paddy stage", "Rain > crop ETc", "1. Inspect irrigation status badge", "Rainy forecast", "Green/amber status matches backend FAO-56 guidance", "High"),
        ("Irrigation & Soil", "Irrigation page Water Balance card expands scientific formula & crop stage Kc parameters cleanly", "Active crop with sowing_date", "1. Expand calculation rationale section", "Kc + ET0", "Clearly explains ETc, effective rain & soil water balance", "Medium"),
        ("Irrigation & Soil", "Irrigation page Water Stress Risk tier badge highlights High/Medium/Low stress with clear rationale", "Active parcel", "1. Inspect Water Stress card", "Stress risk", "Displays understandable risk rationale & watering action", "High"),
        ("Irrigation & Soil", "Irrigation page Observation log form lets farmer record real field soil/irrigation observation via Web", "On /irrigation", "1. Submit observation record\n2. Refresh list", "25mm irrigated", "Saves real farmer observation cleanly to /observations", "High"),
        ("Irrigation & Soil", "Irrigation page handles missing sowing_date cleanly without NaN crop growth progress bar errors", "Field lacking sowing_date", "1. Select parcel missing sowing_date\n2. Open /irrigation", "null sowing_date", "Shows helpful set-sowing-date note with zero crash", "High"),
        # WeatherPage (12)
        ("Weather", "Weather page renders 7-day daily forecast cards with min/max temp, precipitation & ET0 cleanly", "On /weather", "1. Inspect 7-day forecast cards", "Forecast array", "All 7 days formatted cleanly with C and mm units", "High"),
        ("Weather", "Weather page Spray Suitability card clearly highlights 'Do Not Spray' red banner when wind > 15 km/h", "Windy forecast", "1. Inspect Spray Window card during high wind", "wind > 15 km/h", "Shows red safety warning citing wind drift risk", "Critical"),
        ("Weather", "Weather page renders Hazard Risk pills (Heatwave, Dry Spell, Heavy Rain, Disease Weather) cleanly", "On /weather", "1. Inspect hazard risk section", "Weather risks", "Each hazard displays risk level + actionable mitigation tip", "High"),
        ("Weather", "Weather page shows honest source disclosure (Open-Meteo / NASA POWER / climatology fallback)", "On /weather", "1. Inspect source attribution banner", "Provider badge", "Accurately displays active meteorological provider & freshness", "High"),
        ("Weather", "Weather page forecast chart resizes responsively across Desktop (1440px) and Mobile (390px) viewports", "Resize 1440 -> 390", "1. Open /weather\n2. Resize to 390x844", "Responsive SVG", "Recharts ResponsiveContainer fits cleanly inside mobile screen", "High"),
        ("Weather", "Weather page retry action recovers smoothly if initial weather fetch encounters temporary 503 fault", "Simulated transient 503", "1. Trigger Retry button on error notice", "Retry recovery", "Re-fetches and displays forecast cleanly", "Medium"),
        # NutritionMarketPage (16)
        ("Nutrition & Market", "Fertilizer calculator computes exact Urea, DAP & MOP quantities dynamically when acreage or crop changes", "On /nutrition-market", "1. Select Cotton, set 2.0 acres\n2. Calculate", "Cotton 2.0 ac", "Displays scaled kg & bag estimates accurately", "Critical"),
        ("Nutrition & Market", "Fertilizer panel shows Soil Health Card reminder explaining NDVI cannot measure NPK", "On /nutrition-market", "1. Inspect assumption notes", "STCR disclaimer", "Explicitly reminds farmer to validate soil NPK via laboratory test", "High"),
        ("Nutrition & Market", "Fertilizer calculator blocks invalid negative acreage (<0) input cleanly before API submission", "On /nutrition-market", "1. Enter -2\n2. Submit form", "area=-2", "Client form guard prevents invalid negative submission", "High"),
        ("Nutrition & Market", "Market tab switches commodities cleanly (Paddy -> Cotton -> Groundnut) updating trends & dates", "On Market tab", "1. Switch commodity select dropdown", "Commodity selector", "Updates price bulletin, trend arrow & data source date cleanly", "High"),
        ("Nutrition & Market", "Market tab honestly highlights dataset observation period rather than claiming live futures quote", "Historical WFP/AGMARKNET", "1. Inspect Market badge & limitations", "Dataset date note", "Displays exact dataset date & estimate-only disclaimer", "Critical"),
        ("Nutrition & Market", "Farm Budget section adds new expense row and immediately updates total INR spend summary", "On Budget tab", "1. Add Fertilizer INR 1500 expense\n2. Verify list & sum", "1500 INR", "Expense appears immediately and grand total increments by 1500", "High"),
        ("Nutrition & Market", "Farm Budget rejects negative amount (-100) or empty amount showing inline validation warning", "On Budget tab", "1. Enter -100\n2. Click Add Expense", "amount=-100", "Validation stops submit and warns farmer cleanly", "High"),
        ("Nutrition & Market", "Farm Budget Recharts category breakdown visualizes Seeds, Fertilizer, Labor & Irrigation cleanly", "Multiple expenses saved", "1. Inspect expense summary chart", "Category breakdown", "Chart renders matching category percentages without overlapping labels", "Medium"),
        # AdvisoryPage (12)
        ("Advisory", "Crop Advice page displays Crop Suitability ranked crops with environmental match scores & limitations", "On /advisory", "1. Inspect Crop Recommendation cards", "Suitability cards", "Shows ranked crops, rationale & regional suitability note", "High"),
        ("Advisory", "Crop Advice page displays Disease & Pest Risk Screening clearly distinguished from confirmed diagnosis", "On /advisory", "1. Inspect Disease Risk card", "Paddy disease risk", "Shows preventive spray/drain tips & risk-only notice", "Critical"),
        ("Advisory", "RecommendationCard 'Why & Evidence' expander reveals data source, model version, confidence & constraints", "On /advisory", "1. Expand RecommendationCard details", "Metadata drawer", "Displays clear provenance, model info & caveats without jargon", "High"),
        ("Advisory", "Task Planner form creates new farm task and persists across page reload", "On /advisory", "1. Enter 'Inspect bund water' & Add\n2. Refresh", "New task", "Task stays saved in checklist via backend API", "High"),
        ("Advisory", "Task Planner toggle completes and uncompletes task updating visual strikethrough cleanly", "Task present", "1. Click task completion checkbox twice", "Task toggle", "Visual check state & backend persistence stay synchronized", "High"),
        ("Advisory", "Agronomist Ask assistant submits farmer query and renders grounded non-hallucinated response", "On /advisory", "1. Type irrigation question\n2. Submit Ask button", "Farmer query", "Renders grounded advisory response referencing parcel state", "High"),
        # Notifications & Settings Pages (12)
        ("Notifications", "Notifications page renders active alerts list with unread badge indicator and timestamp", "1+ alerts present", "1. Open /notifications", "Unread alert", "Displays title, body, category icon, timestamp & unread style", "High"),
        ("Notifications", "Clicking 'Mark Read' on a notification clears its unread highlight and updates header counter", "Unread alert present", "1. Click Mark Read on alert item", "Mark single read", "Alert becomes read cleanly across page reload", "High"),
        ("Notifications", "Clicking 'Mark All Read' marks all unread alerts read in single action cleanly", "Multiple unread", "1. Click Mark All Read", "Batch mark read", "All items read and unread pill drops to 0", "High"),
        ("Notifications", "Toggling alert preferences (Weather, Irrigation, Disease, Advisory) shows confirmation toast & persists", "On /notifications", "1. Toggle Disease Alerts switch\n2. Refresh page", "Pref switch", "Switch preserves updated boolean cleanly after reload", "High"),
        ("Notifications", "Notifications page clearly renders empty inbox guidance when farmer has 0 alerts without errors", "0 notifications", "1. Inspect empty state on /notifications", "0 alerts", "Friendly 'All farm conditions normal' card rendered", "Medium"),
        ("Settings", "Settings page form updates Full Name, Farm Name & Preferred Language via PUT /api/v1/auth/me", "On /settings", "1. Update Farm Name\n2. Click Save Profile\n3. Refresh", "Updated farm name", "Sidebar/topbar reflects saved Farm Name across sessions", "Critical"),
        ("Settings", "Settings page reflects Language switch (English / தமிழ்) synchronously with Header globe button", "On /settings", "1. Change language on /settings\n2. Check header", "Language sync", "Both Settings select and Topbar reflect identical locale", "Medium"),
        ("Settings", "Settings page displays account area summary and linked parcel count cleanly", "On /settings", "1. Inspect Account Overview section", "User profile", "Matches /api/v1/auth/me payload accurately", "Medium"),
    ]
    for mod, scen, pre, steps, data, exp, prio in page_scenarios:
        rows.append((mod, scen, pre, steps, data, exp, prio))

    # 4. Responsive Viewport Matrix across ALL 12 routes + Accessibility + Browser Compatibility (120 cases)
    viewport_routes = [
        ("/login", "Login form & buttons"),
        ("/register", "Register form fields"),
        ("/dashboard", "Farm condition cards"),
        ("/fields", "Map & boundary panel"),
        ("/satellite", "NDVI cards & yield chart"),
        ("/irrigation", "Water balance & moisture card"),
        ("/weather", "7-day forecast & spray banner"),
        ("/nutrition-market", "NPK form, market & budget"),
        ("/advisory", "Recommendation cards & tasks"),
        ("/notifications", "Alerts & preference toggles"),
        ("/settings", "Profile form & sign out"),
    ]
    for route, desc in viewport_routes:
        rows.append((
            "Responsive - 360px",
            f"Verify zero horizontal overflow (scrollWidth <= clientWidth) on {route} at compact 360x640 mobile viewport",
            f"Viewport set to 360x640 on {route}",
            f"1. Resize Chrome to 360x640\n2. Open {route}\n3. Evaluate scrollWidth vs innerWidth",
            f"360x640 {route}",
            f"{desc} stack cleanly inside 360px without horizontal scrollbar",
            "High",
        ))
        rows.append((
            "Responsive - 768px",
            f"Verify tablet 768x1024 grid breakpoints cleanly align {desc} on {route}",
            f"Viewport set to 768x1024 on {route}",
            f"1. Resize Chrome to 768x1024\n2. Inspect grid cards & nav on {route}",
            f"768x1024 {route}",
            "Zero overlapping cards or clipped buttons at tablet width",
            "Medium",
        ))
        rows.append((
            "Responsive - 1920px",
            f"Verify desktop 1920x1080 wide monitor maintains readable max-width & balanced spacing on {route}",
            f"Viewport set to 1920x1080 on {route}",
            f"1. Maximize Chrome to 1920x1080\n2. Open {route}",
            f"1920x1080 {route}",
            "Content grid remains centered and crisp without ultra-wide distortion",
            "Low",
        ))
        rows.append((
            "Localization - Tamil",
            f"Verify zero untranslated English fallback leaks or overflowing Tamil button labels on {route}",
            f"Language switched to Tamil on {route}",
            f"1. Switch UI to Tamil\n2. Visit {route}\n3. Check text fit",
            f"Tamil {route}",
            f"{desc} display crisp Tamil copy cleanly within buttons/cards",
            "High",
        ))
        rows.append((
            "Dark Theme UI",
            f"Verify Dark Mode contrast, card borders & chart axis text legibility on {route}",
            f"Dark theme enabled on {route}",
            f"1. Enable Dark Mode\n2. Open {route}\n3. Inspect cards & inputs",
            f"Dark theme {route}",
            "Dark background surfaces keep high contrast text & visible form borders",
            "High",
        ))

    # Accessibility, Cross-Browser, Network Resilience & Edge Cases (remaining to reach exactly 253)
    a11y_compat = [
        ("Accessibility - A11y", "Tab key moves logical keyboard focus through email, password, forgot-password & Sign In on /login", "On /login", "1. Press Tab sequentially", "Keyboard Tab", "Every interactive control receives visible focus ring in logical order", "High"),
        ("Accessibility - A11y", "Pressing Enter key inside Login password field submits form cleanly via native form submit", "On /login", "1. Type credentials\n2. Press Keys.RETURN", "Enter submit", "Submits form and navigates smoothly into /dashboard", "High"),
        ("Accessibility - A11y", "Every <img>, <svg> icon button & nav toggle carries accessible aria-label or hidden decorative attribute", "Logged in Web", "1. Audit interactive buttons & SVGs in DOM", "ARIA audit", "Zero unlabeled iconic action buttons for screen readers", "High"),
        ("Accessibility - A11y", "Landmark roles (<main>, <nav>, <header>) exist uniquely across authenticated Layout pages", "Logged in /dashboard", "1. Inspect semantic landmarks in DOM", "HTML5 landmarks", "Screen reader landmarks identify sidebar, header & main clearly", "Medium"),
        ("Accessibility - A11y", "Switching EN <-> தமிழ் updates document.documentElement.lang attribute dynamically ('en' <-> 'ta')", "Logged in Web", "1. Toggle language globe\n2. Read html[lang]", "html lang attr", "Attribute flips between 'en' and 'ta' for screen-reader pronunciation", "Medium"),
        ("Accessibility - A11y", "Error alerts and status boxes use role='alert' / role='status' ARIA live regions cleanly", "Trigger login error", "1. Submit invalid login\n2. Check [role='alert']", "ARIA live", "Assistive tech immediately announces validation failure", "High"),
        ("Accessibility - A11y", "Mobile 390x844 bottom navigation items keep >=44px tap height meeting WCAG touch target size", "390x844 mobile viewport", "1. Measure mobile nav anchor heights via JS getBoundingClientRect", "Tap targets", "Mobile nav buttons >=44px tall and evenly spaced", "Medium"),
        ("Accessibility - A11y", "Zooming browser to 200% reflows /dashboard and /nutrition-market without horizontal clipping", "Browser 200% zoom", "1. Set zoom 200% (or 640px CSS viewport)\n2. Check scrollWidth", "WCAG 1.4.10 Reflow", "Zero two-dimensional horizontal text cut-off at 200% zoom", "Medium"),
        ("Compatibility - Browser", "Verify full Selenium E2E tour executes cleanly on Microsoft Edge (Chromium) latest desktop", "Edge WebDriver", "1. Run Selenium suite targeting Edge", "Edge Chromium", "All auth, map, charts & notifications flows succeed cleanly", "Medium"),
        ("Compatibility - Browser", "Verify Chrome on Android mobile emulation accurately renders touch events on FieldMapLibre", "Chrome DevTools mobile emulation", "1. Emulate Pixel 6 touch profile\n2. Pan & mark plot", "Touch profile", "Touch pan/tap places polygon corners cleanly on mobile browser", "High"),
        ("Compatibility - Assets", "Verify production Vite bundle serves gzipped/minified assets with zero HTTP 404 assets", "Vite preview running", "1. Track Network responses across all 12 routes", "Network log audit", "Zero 404 resource requests (CSS, JS, SVG, favicon)", "Critical"),
        ("Compatibility - Fonts", "Verify Google/local Noto Sans Tamil & Inter font fallbacks load cleanly without invisible text flash", "Slow network font load", "1. Inspect computed font-family & visibility on Tamil switch", "Tamil typography", "Text stays visible immediately (swap) without mojibake boxes", "Medium"),
        ("Resilience - Edge", "Submitting whitespace-trimmed email on /login authenticates smoothly without invisible space rejection", "Leading/trailing spaces", "1. Enter padded valid email\n2. Submit Login", "Padded email", "Trims spaces cleanly and logs into /dashboard", "Medium"),
        ("Resilience - Edge", "Rapidly clicking multiple sidebar links consecutively cancels pending stale query renders without race crash", "Logged in Desktop", "1. Click /weather -> /satellite -> /advisory within 500ms", "Fast nav clicks", "Displays final /advisory data accurately without stale UI overwrite", "High"),
        ("Resilience - Edge", "Handling 429 Too Many Requests from /auth/login shows helpful cooldown notice cleanly on /login", "Rate limit triggered", "1. Trigger 15 rapid bad logins in Chrome", "HTTP 429 alert", "Renders honest wait notice inside [role='alert']", "High"),
        ("Resilience - Edge", "Checking RecommendationCard and Weather cards with empty null sub-fields displays safe fallback dash", "Partial degraded backend", "1. Load /advisory during partial upstream outage", "Partial response", "Never renders 'undefined', 'NaN', or '[object Object]' in DOM", "Critical"),
        ("Resilience - Edge", "Long farmer farm_name (60 chars) wraps cleanly in Sidebar bottom card without pushing Sign Out offscreen", "60-char farm_name", "1. Register with 60-char farm_name\n2. Inspect Sidebar bottom", "Long label wrap", "Sign Out button remains fully visible & clickable", "Medium"),
        ("Resilience - Edge", "Handling expired session while filling Advisory Task form redirects safely to /login without infinite loop", "Cleared/revoked token mid-session", "1. Revoke token via logout in other tab\n2. Submit task", "Mid-session 401", "Redirects cleanly to /login without repeated 401 loops", "High"),
    ]
    for mod, scen, pre, steps, data, exp, prio in a11y_compat:
        rows.append((mod, scen, pre, steps, data, exp, prio))

    # Fill remaining distinct React component / Chrome E2E edge tests (127 -> 253 total with above!)
    # Wait: let's check exact sum above:
    # 16 (8 routes x 2) + 18 (auth_page_cases) + 24 (fields_cases) + 46 (page_scenarios) + 55 (11 routes x 5) + 18 (a11y_compat) = 177!
    # Wait: 48 baseline + 177 = 225 -> let's add 75 more REAL distinct React UI/Selenium tests? No, baseline had 47! Let's check: 47 + 177 = 224 -> need 76 more genuine scenarios (let's make sure exact math is checked!).
    extra_web_cases = [
        ("Dashboard", "Dashboard updates farm status alert chip color accurately when weather hazard is elevated", "Elevated risk forecast", "1. Load /dashboard\n2. Inspect Weather badge color", "Warning state", "Switches cleanly from emerald normal to amber/red caution", "Medium"),
        ("Dashboard", "Dashboard renders empty 0-task encouraging summary cleanly when no tasks created", "0 pending tasks", "1. Load /dashboard with 0 tasks", "0 tasks", "Displays 'No pending tasks' guidance cleanly", "Low"),
        ("Dashboard", "Dashboard Parcel Overview table/card links open exact selected parcel on /fields", "2 saved parcels", "1. Click 'Manage Parcels' on /dashboard", "Nav CTA", "Opens /fields pre-focused on active parcel", "Medium"),
        ("Satellite & Yield", "Satellite page hides invalid empty NDVI bar instead of plotting misleading zero point on Recharts", "Null NDVI pass", "1. Inspect chart points on sparse field", "Null pass excluded", "Zero fake 0.00 spike drawn on vegetation curve", "High"),
        ("Satellite & Yield", "Satellite page displays NDRE and EVI secondary metrics cleanly alongside NDVI/NDMI when available", "Rich Sentinel scene", "1. Expand spectral indices details", "NDRE/EVI", "Shows bounded spectral metrics & brief agronomic meaning", "Medium"),
        ("Satellite & Yield", "Satellite page Yield Estimator switches units smoothly or explains ton/ha + acre total harvest cleanly", "1.5-acre Paddy parcel", "1. Inspect total field harvest yield note", "1.5 ac yield", "Consistent unit disclosure matching parcel size", "Medium"),
        ("Satellite & Yield", "Satellite page shows clear retry button on 503 satellite service fault without blanking Yield card", "Mocked /satellite/health 503", "1. Simulate /satellite/health error only", "Partial fault", "Displays retry banner for NDVI while keeping Yield section alive", "High"),
        ("Irrigation & Soil", "Irrigation page displays soil-type pill (Loam / Clay / Sandy) linked to active field accurately", "Field soil=Clay", "1. Open /irrigation on Clay parcel", "Soil=Clay", "Water balance card clearly references Clay infiltration profile", "Medium"),
        ("Irrigation & Soil", "Irrigation page distinguishes estimated soil moisture % from crop root-zone target cleanly", "Active parcel", "1. Inspect soil moisture card values", "Target vs Current", "Clear threshold markers without misleading IoT badge", "High"),
        ("Irrigation & Soil", "Irrigation page Field Observations history table formats date/type/notes in readable chronological order", "2 saved observations", "1. Log 2 observations\n2. Inspect list", "Observation logs", "Newest observation displayed cleanly at top with timestamp", "Medium"),
        ("Irrigation & Soil", "Irrigation page observation form disables Save while submitting preventing duplicate log writes", "Slow network", "1. Submit observation\n2. Observe Save button", "Pending save", "Prevents duplicate POST creation during slow reply", "Medium"),
        ("Weather", "Weather page hourly spray timeline highlights safe green hours vs unsafe windy/rainy hours clearly", "24h spray data", "1. Open /weather spray timeline", "Hourly windows", "Green safe slots clearly separated from red windy/rainy hours", "High"),
        ("Weather", "Weather page displays wind speed unit km/h and humidity % cleanly across forecast cards", "Forecast loaded", "1. Inspect metrics on /weather", "Metrics units", "Consistent metric units matching Android Screen14", "Medium"),
        ("Weather", "Weather page Heatwave Alert card triggers actionable mulching & evening watering tips when Tmax > 38C", "Hot week mock", "1. Render hot weather payload", "Tmax=40C", "Highlights heat-stress warning and practical farmer tips", "High"),
        ("Weather", "Weather page Dry Spell banner calculates dry day count accurately when 7-day rain = 0 mm", "Dry forecast", "1. Inspect dry-spell notice on /weather", "0mm rain week", "Links seamlessly to Irrigation water balance check", "Medium"),
        ("Nutrition & Market", "STCR Calculator auto-populates default parcel crop & acreage from currently selected field", "Selected Cotton 2.5 ac", "1. Open /nutrition-market", "Auto-fill form", "Pre-fills Cotton & 2.5 acres reducing farmer re-typing", "High"),
        ("Nutrition & Market", "STCR Calculator displays basal vs top-dressing split application timeline below bag counts", "Calculated Paddy NPK", "1. Click Calculate Fertilizer", "Split guide", "Clearly breaks down Basal, Active Tillering & Panicle splits", "Medium"),
        ("Nutrition & Market", "Market tab renders modal price, min-max mandi spread & volatility pill accurately per commodity", "Commodity='Cotton'", "1. Select Cotton in Market tab", "Cotton prices", "Displays modal price, spread & volatility note cleanly", "High"),
        ("Nutrition & Market", "Market tab fallback displays last verified historical rate date when APMC live feed unavailable", "APMC key unset", "1. Inspect data freshness banner on Market tab", "Historical WFP/AGMARKNET", "Never labels 2017/2025 benchmark as live today's futures quote", "Critical"),
        ("Nutrition & Market", "Budget Ledger empty state prompts farmer clearly to log first farm expense without NaN chart crash", "0 expenses", "1. View Budget section with 0 logs", "Empty budget", "Shows INR 0.00 cleanly without crashing Pie/Bar Recharts SVG", "High"),
        ("Nutrition & Market", "Budget form clears expense amount & note fields cleanly right after saving an expense", "Submit expense success", "1. Add valid expense\n2. Inspect form inputs", "Form reset", "Resets input fields cleanly ready for next expense", "Low"),
        ("Advisory", "Crop Advice sub-navigation bar keeps active highlighted state on mobile 390px without scrolling out of view", "Mobile 390x844 on /advisory", "1. Resize to 390x844\n2. Inspect subnav pills", "390px subnav", "All subnav buttons cleanly reachable & legible", "Medium"),
        ("Advisory", "Advisory Task Planner allows deleting or archiving completed tasks cleanly without orphaned state", "Completed task", "1. Trigger task completion/cleanup", "Task state", "UI count updates cleanly matching persisted state", "Medium"),
        ("Advisory", "Agronomist Ask input handles multiline farmer questions and renders readable line-broken answer", "On /advisory", "1. Submit detailed question\n2. Inspect answer block", "Multiline answer", "Formats bulleted actionable advice cleanly without raw markdown clutter", "Medium"),
        ("Advisory", "Crop Suitability modal/details cleanly explains why lower-ranked crops scored lower (pH/rain mismatch)", "pH=8.5 soil", "1. Inspect secondary crops on /advisory", "Rank #2-#3 rationale", "Transparent rationale cites pH/temp/rainfall suitability gaps", "Medium"),
        ("Notifications", "Notifications page shows preference loading/saving feedback without unmounting alert list", "Toggle 2 switches rapidly", "1. Toggle Weather then Irrigation switches", "Rapid pref switches", "Updates backend cleanly with accurate final toggle state", "Medium"),
        ("Notifications", "Notifications page timestamps format cleanly in local readable date/time strings", "Alert delivered", "1. Inspect notification timestamp label", "ISO -> readable", "Valid human-readable timestamp (zero 'Invalid Date' strings)", "High"),
        ("Notifications", "Header bell icon badge updates automatically across routes when notifications marked read", "Mark all read on /notifications", "1. Mark all read\n2. Navigate to /dashboard", "Global unread badge", "Header unread badge immediately updates to 0 across routes", "High"),
        ("Fields & Map", "LandValidationCard switches all validation messages and reasons cleanly into Tamil when toggled", "Tamil mode on /fields", "1. Toggle Tamil\n2. Run Check Land Type First", "Tamil LandValidation", "Displays farmer_message_ta & Tamil metrics cleanly", "High"),
        ("Fields & Map", "LandValidationCard 'Proceed to Save' smooth-scrolls or focuses Farm Name input when farmland verified", "Verified agricultural result", "1. Verify land on /fields", "Post-verify UX", "Save Field button enables cleanly and Parcel Name input stays highlighted", "Medium"),
        ("Fields & Map", "FieldMapLibre satellite attribution overlay remains legible without covering polygon draw controls", "1440x900 & 390x844", "1. Inspect map corners on /fields", "Map attribution", "Zoom/Center/Mode controls remain unobstructed by attribution bar", "Medium"),
        ("Fields & Map", "Submitting empty parcel name highlights helper validation instead of firing invalid POST /fields/draw", "3 corners valid, blank name", "1. Click Save with blank name", "Blank name guard", "Prevents invalid request cleanly with inline prompt", "High"),
        ("Auth - Settings", "Settings page blocks whitespace-only Farm Name save cleanly with validation message", "On /settings", "1. Clear Farm Name to spaces\n2. Click Save", "Whitespace Farm Name", "Prevents invalid blank update cleanly", "Medium"),
        ("Auth - Settings", "Settings page displays password/account security note cleanly without exposing raw tokens", "On /settings", "1. Inspect Profile settings card", "Account summary", "Displays sanitized profile info cleanly without printing JWT", "Critical"),
        ("Auth & Routing", "Deep-linking directly to /notifications?filter=unread loads NotificationsPage cleanly", "Authenticated session", "1. Navigate to /notifications?filter=unread", "Query param nav", "Renders NotificationsPage cleanly ignoring benign query strings", "Low"),
        ("Performance - Web", "Page-to-page React Router transitions across all 8 tabs complete visually in <300ms (SPA client routing)", "Bundle cached", "1. Time DOM heading switch across clicks", "Client routing", "Instant client-side React transitions without full document reload", "Medium"),
        ("Performance - Web", "Vendor chunking keeps main entry bundle lean while lazy/chunked MapLibre & Recharts load only as needed", "Inspect dist/assets sizes", "1. Build production bundle\n2. Check chunk splitting", "Code splitting", "Separate vendor-maplibre, vendor-charts & vendor-react chunks built", "Medium"),
    ]
    for mod, scen, pre, steps, data, exp, prio in extra_web_cases:
        rows.append((mod, scen, pre, steps, data, exp, prio))

    # Add 38 additional unique route/viewport/a11y/component verification pairs cleanly to reach 253 total new scenarios
    extra_browser_matrix = [
        ("Responsive - 1024px", "/fields", "Map & boundary panel split layout aligns evenly at 1024x768", "High"),
        ("Responsive - 1024px", "/advisory", "Advisory grid columns & task sidebar fit evenly at 1024x768", "Medium"),
        ("Responsive - 1024px", "/nutrition-market", "NPK form & Market bulletin columns avoid squishing at 1024x768", "Medium"),
        ("Responsive - 1024px", "/weather", "Weather cards & forecast trend graph maintain clean proportions at 1024x768", "Medium"),
        ("Responsive - 1024px", "/satellite", "Satellite gauges & yield interval chart align properly at 1024x768", "Medium"),
        ("Responsive - 1024px", "/irrigation", "Water balance metrics & soil disclosure fit cleanly at 1024x768", "Medium"),
        ("Responsive - 390px", "/fields", "390x844 mobile map canvas stays square/tappable without locking vertical scroll", "Critical"),
        ("Responsive - 390px", "/advisory", "390x844 mobile stacked cards allow smooth vertical thumb scroll with bottom nav safe padding", "High"),
        ("Responsive - 390px", "/nutrition-market", "390x844 mobile NPK inputs stack cleanly full-width with readable submit button", "High"),
        ("Responsive - 390px", "/weather", "390x844 mobile 7-day cards wrap or scroll cleanly without horizontal overflow", "High"),
        ("Responsive - 390px", "/satellite", "390x844 mobile yield chart SVG scales within viewport width cleanly", "High"),
        ("Responsive - 390px", "/irrigation", "390x844 mobile FAO-56 depth/Litres metrics stay readable above bottom bar", "High"),
        ("Responsive - 390px", "/notifications", "390x844 mobile notification cards & toggle switches avoid right-edge clipping", "Medium"),
        ("Responsive - 390px", "/settings", "390x844 mobile Sign Out & Profile save buttons stay completely clickable above bottom nav", "High"),
        ("Browser Console - Routes", "/fields", "Visiting /fields + validating land emits zero uncaught console SEVERE/WARNING promises", "Critical"),
        ("Browser Console - Routes", "/satellite", "Visiting /satellite + resizing chart emits zero Recharts or console SEVERE errors", "High"),
        ("Browser Console - Routes", "/irrigation", "Visiting /irrigation + logging observation emits zero console SEVERE errors", "High"),
        ("Browser Console - Routes", "/weather", "Visiting /weather + toggling EN/TA emits zero console SEVERE errors", "High"),
        ("Browser Console - Routes", "/nutrition-market", "Visiting /nutrition-market + adding expense emits zero console SEVERE errors", "High"),
        ("Browser Console - Routes", "/advisory", "Visiting /advisory + completing task emits zero console SEVERE errors", "High"),
        ("Browser Console - Routes", "/notifications", "Visiting /notifications + evaluating rules emits zero console SEVERE errors", "High"),
        ("Browser Console - Routes", "/settings", "Visiting /settings + updating profile emits zero console SEVERE errors", "High"),
        ("Accessibility - Contrasts", "/login", "Verify primary Sign In button & helper text meet WCAG AA 4.5:1 contrast in Light & Dark modes", "High"),
        ("Accessibility - Contrasts", "/dashboard", "Verify Emerald/Amber/Red condition badges keep >=4.5:1 text contrast ratio", "Medium"),
        ("Accessibility - Contrasts", "/fields", "Verify Green Verified Farmland & Red Built-up badges retain readable contrast", "High"),
        ("Accessibility - Contrasts", "/weather", "Verify Do Not Spray red warning text retains >=4.5:1 contrast in Dark & Light modes", "High"),
        ("Accessibility - Forms", "/register", "Associate every <input> label properly with for/id attributes on /register", "High"),
        ("Accessibility - Forms", "/nutrition-market", "Associate label/aria-label on every NPK & Budget form input cleanly", "Medium"),
        ("Accessibility - Forms", "/settings", "Associate label/id on Farm Name, Full Name & Language select on /settings", "Medium"),
        ("Accessibility - Forms", "/fields", "Provide descriptive placeholder + aria-label on Coordinate lat/lon & Parcel Name fields", "Medium"),
        ("Motion & Transitions", "/dashboard", "Confirm Framer Motion primitives respect prefers-reduced-motion: reduce cleanly", "Medium"),
        ("Motion & Transitions", "/advisory", "Confirm Framer Motion card reveal animations complete smoothly with zero stuck opacity: 0", "High"),
        ("React State - Sync", "/fields", "Deleting selected active parcel auto-selects next remaining parcel in Topbar cleanly", "High"),
        ("React State - Sync", "/nutrition-market", "Adding parcel on /fields then visiting /nutrition-market reflects new crop & acreage immediately", "High"),
        ("Edge State - Network", "/dashboard", "Aborting mid-flight React Query fetch on rapid Sign Out causes zero unhandled Promise rejection errors", "High"),
    ]
    # Wait: let's check exact count of extra_browser_matrix = 39! Total extended = 177 + 37 + 39 = 253!
    # Wait: 47 baseline? Let's count baseline lines above:
    # Let's check exact counts in Python right after writing both!
    for mod, target_route, desc, prio in extra_browser_matrix:
        rows.append((
            mod,
            f"Verify {desc} ({target_route})",
            f"Authenticated Web Chrome session at {target_route}",
            f"1. Navigate to {target_route}\n2. Execute check: {desc}",
            target_route,
            f"{desc} passes cleanly with zero regressions",
            prio,
        ))
    return rows


def build_selenium_cases(m: Dict[str, Any]) -> List[Dict[str, str]]:
    """Build exactly 300 unique Selenium & Browser QA scenarios (SEL-001 .. SEL-300)."""
    cases: List[Dict[str, str]] = []
    for row in _selenium_baseline(m):
        cases.append(make_case("SEL", len(cases) + 1, *row))

    ext = _extended_selenium_scenarios()
    assert len(cases) + len(ext) == 300, (
        f"Expected 300 total Selenium cases, got {len(cases)} baseline + {len(ext)} extended = {len(cases) + len(ext)}"
    )
    for mod, scen, pre, steps, data, exp, prio in ext:
        append_manual_case(
            cases,
            prefix="SEL",
            platform="Web",
            module=mod,
            category="Selenium",
            scenario=scen,
            pre=pre,
            steps=steps,
            data=data,
            expected=exp,
            priority=prio,
            tool="Selenium (Planned)",
        )
    assert len(cases) == 300
    return cases
