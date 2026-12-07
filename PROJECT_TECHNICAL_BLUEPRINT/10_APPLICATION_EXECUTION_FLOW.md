# 10. Complete Application Execution Flow

## 1. Backend Startup (`backened/app.py`)
1. `app.py` imports `ml_engine`, which calls `reload_model_bundle()` at module import time to load `crop_stress_models.joblib` and verify `model_registry.json`.
2. `FastAPI` initializes (`app`), attaches `CORSMiddleware` and `add_ui_cache_control`, and mounts `../frontend` at `/ui`.
3. `uvicorn app:app` begins listening for HTTP requests.

## 2. Frontend Initialization (`frontend/script.js`)
1. Browser loads `/ui/index.html`, `style.css`, `vendor/chart.umd.min.js`, and `script.js`.
2. `initAuthSession()` runs immediately:
   - Applies saved theme (`applyTheme(state.theme)`) and language (`applyLanguage(state.lang)`).
   - Checks `localStorage.getItem("gd_auth_token")`.
   - If absent -> calls `updateHomeHeroButton()` and `showPage("home")` (playing `hero-farm.mp4`).
   - If present -> calls `GET /api/auth/me` via `apiFetch()`. On `200`, calls `applyOfficerSession(data.officer)`, routes to `"mandal"` or `"village"`, and calls `loadAllData(true)`. On `401`/`403`, clears token and returns to `"home"`.

## 3. Database Connection Establishment (`backened/database.py`)
1. When any endpoint calls `get_connection()`, it checks `DB_BACKEND` (`auto`, `mysql`, `sqlite`).
2. Unless `DB_BACKEND=sqlite` or within the 60s cooldown, it attempts `mysql.connector.connect(...)` using `.env` / environment variables (`cropcare_db`).
3. If MySQL fails, `_ensure_sqlite_seeded()` initializes `cropcare_local.db` from `cropcare_db.sql` (if empty) and returns `_SQLiteCompatConnection`.

## 4. Login, Dashboard Fetch, Forms, Predictions & Reports
- **Login**: `#loginForm` (`POST /api/auth/login`) or `#demoUserBtn` (`POST /api/auth/demo-login`) -> `auth_service.authenticate_officer()` -> verifies PBKDF2 hash -> inserts `officer_sessions` row -> returns HS256 JWT -> frontend stores token and calls `loadAllData(true)`.
- **Dashboard Fetch**: `loadAllData()` checks `/health` (updates `#dbStatusBadge` with active `db_backend`), fetches `/api/filters` + `/api/dashboard`, populates dropdowns, and calls `renderVillagePage()`, `renderSummaryPage()`, and `renderMandalPage()`.
- **Form Submission**: `#addFarmerForm` sends `POST /api/farmers/register` -> `app.py` inserts into `farmers`, `fields`, `field_observations`, runs `ml_engine.run_stress_prediction()`, inserts `analysis_reports`, commits transaction, and refreshes `loadAllData(false)`.
- **Predictions**: `run_stress_prediction()` builds a 21-column `DataFrame`, calls `classifier.predict()` / `predict_proba()` and `regressor.predict()`, computes `calculate_irrigation_priority()`, and derives `get_contributing_factors()`.
- **Reports**: `#exportPdfBtn` / `#exportExcelBtn` -> `GET /api/reports/export` -> `build_dashboard_analytics()` -> `generate_pdf_report()` / `generate_excel_report()` -> streams binary response.
- **Error Handling**: `apiFetch()` catches `401` responses and calls `clearAuthSession("Your session expired...")`; API/validation errors (`422`, `403`, `500`) display in `#globalError` (`setError()`).
