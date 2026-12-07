# 04. Complete Frontend Architecture

## 1. Single-Page Application (SPA) Structure
The frontend is a **zero-build Vanilla JS SPA** served directly by FastAPI at `/ui/`. All views live in `frontend/index.html` as `<section id="page-*" class="page">`, and `showPage(pageName)` in `frontend/script.js` toggles `.active` (`display: block` vs `display: none`).

### Pages in `frontend/index.html`
1. **`#page-login`**: 70% video / 30% dark botanical login panel (`#loginForm`, `#demoUserBtn`, `#togglePasswordBtn`, `#forgotPasswordBtn`, `#loginBackHomeBtn`).
2. **`#page-home`**: Full-viewport `hero-farm.mp4` video hero with floating hamburger (`#homeHamburgerBtn`), language/theme pills, and **Login / Open Menu** CTA (`#heroOpenMenuBtn`).
3. **`#page-village`**: Village Officer main workspace — KPI strip (`Total Farmers`, `Total Fields`, `High Stress Fields`, `Need Water Now`), cascading filter strip (`Village`, `Crop Health`, `Sort By`, `Search`), paginated farmer table (`10` rows/page), and action buttons (`Summary (Need Water)`, `+ Add Farmer`).
4. **`#page-analyze`**: Deep-dive farmer & field analysis — farmer switcher, multi-crop priority summary, 100% water allocation cards, field-level metrics, contributing factors, FAO-56 water breakdown, historical Chart.js moisture/NDVI/stress trend charts, Officer Irrigation Decision form (`#decisionForm`), and contextual YouTube tutorial links (`buildYouTubeTutorials()`).
5. **`#page-summary`**: Prioritised risky farmers list (`All Farmers`, `Water Now`, `Water Soon`, `Safe` tier filters) with plain-language reasons and actions.
6. **`#page-add-farmer`**: Register new farmer or add a plot to an existing farmer (`#addFarmerForm`) with full soil/weather/NPK/NDVI observation inputs.
7. **`#page-mandal`**: Mandal Officer dashboard — mandal selector, 5 KPI cards, 2 Chart.js village comparison charts, clickable village breakdown table with inline farmer drilldown (`showVillageDrilldown()`), and Village Officer field actions log (`#mandalActionsBody`).
8. **`#page-reports`**: Report type selector (`village`, `farmer`, `crop`, `irrigation`, `comparison`, `mandal`, `historical`), cascading filters, key analytical observations, 2 Chart.js charts, preview table, and **Export PDF** / **Export Excel** buttons.

## 2. State Management (`frontend/script.js`)
State is held in a single global `state` object + `localStorage`:
- **`localStorage`**: `gd_auth_token` (Bearer JWT), `gd_lang` (`"en"` or `"te"`), `gd_theme` (`"light"` or `"dark"`).
- **In-memory `state`**: `officer`, `filtersMeta`, `dashboard`, `currentAnalysis`, `currentRoute`, `previousRoute`, `farmerPage`, `farmerPageSize` (`10`), `summaryTier`, `charts` (Chart.js instances destroyed before re-render via `destroyChart()`).

## 3. Button-to-Backend-to-UI Trace Flows

### Trace A: Login / Demo User
`#loginForm` submit (or `#demoUserBtn` click) -> `script.js` (`fetch POST /api/auth/login` or `/api/auth/demo-login`) -> `app.py` (`api_login` / `api_demo_login`) -> `auth_service.authenticate_officer()` -> `officer_accounts` + `officer_sessions` -> returns `{ access_token, officer }` -> `setAuthToken()`, `applyOfficerSession()`, `showPage(landing)`, `loadAllData(true)`.

### Trace B: View Farmer Field Analysis
Table **Analyze** button (`openAnalyzePage(fieldId, "village", farmerId)`) -> `apiFetch("GET /api/farmers/{farmerId}/analysis")` -> `app.py` (`api_farmer_analysis` + `assert_farmer_authorized`) -> `analytics_service.get_farmer_multi_crop_analysis()` -> `ml_engine` (Random Forest + FAO-56) + `weather_service` + `agronomy_service` -> returns JSON -> `script.js` renders KPIs, Chart.js trends, allocation cards, and YouTube links on `#page-analyze`.

### Trace C: Save Officer Irrigation Decision
`#decisionForm` submit -> `apiFetch("POST /api/fields/{fieldId}/decisions")` -> `app.py` (`record_irrigation_decision`) -> inserts into `irrigation_decisions` -> returns saved decision -> `script.js` refreshes decision history list (`loadFieldDecisions`).

### Trace D: Export PDF / Excel Report
`#exportPdfBtn` / `#exportExcelBtn` click -> `exportReport("pdf" | "excel")` -> `apiFetch("GET /api/reports/export?...")` -> `app.py` (`api_export_report`) -> `analytics_service.build_dashboard_analytics()` -> `report_generator.generate_pdf_report()` / `generate_excel_report()` -> streams binary blob -> browser triggers file download.

## 4. Frontend-to-Backend Interaction Diagram

```mermaid
sequenceDiagram
    participant UI as "Browser (script.js)"
    participant API as "FastAPI (app.py)"
    participant AUTH as "auth_service.py"
    participant SVC as "analytics + ml + weather"
    participant DB as "MySQL / SQLite"

    UI->>API: "POST /api/auth/login or /demo-login"
    API->>AUTH: "authenticate_officer()"
    AUTH->>DB: "SELECT officer_accounts + INSERT officer_sessions"
    AUTH-->>API: "HS256 JWT + officer profile"
    API-->>UI: "200 OK {access_token, officer}"

    UI->>API: "GET /api/dashboard (Authorization: Bearer JWT)"
    API->>AUTH: "get_current_officer() -> verify JWT + session"
    API->>SVC: "build_dashboard_analytics(scoped_m, scoped_v)"
    SVC->>DB: "JOIN farmers, fields, observations, reports"
    SVC-->>API: "KPIs, charts, farmer_directory, field_records"
    API-->>UI: "200 OK JSON"
```
