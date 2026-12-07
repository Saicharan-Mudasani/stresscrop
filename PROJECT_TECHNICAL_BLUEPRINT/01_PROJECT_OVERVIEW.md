# 01. Complete Project Overview — GramDrishti AI

## 1. What Is the Project?
**GramDrishti AI** (*Crop Stress and Irrigation Priority Decision Support System*) is a full-stack, role-based agricultural decision-support web application built with **Python FastAPI**, **Scikit-learn**, **MySQL / SQLite**, and **Vanilla HTML/CSS/JavaScript + Chart.js**.

It enables agriculture officers to monitor crop water stress at the village and mandal levels, rank which farms and plots need irrigation first, compute FAO-56-inspired water volumes (`m³` and litres), combine live 24-hour rainfall forecasts with field telemetry, log officer irrigation actions/follow-ups, and export PDF/Excel reports in **English** and **Telugu (`తెలుగు`)**.

## 2. Real-World Problem Solved
Rural agriculture officers oversee dozens of farmers across multiple villages and mandals, often without an objective, unified way to answer:
1. **Which crop plot is under the highest water stress right now?**
2. **Which farmer should receive limited canal/borewell water first?**
3. **How much water (`m³` / litres) does each crop need based on its growth stage, soil type, and irrigation method?**
4. **Should irrigation be postponed because rainfall is forecast in the next 24 hours?**

GramDrishti AI turns 21 soil, weather, vegetation (`NDVI`), and crop-stage inputs into actionable rankings, plain-language farmer summaries, and printable reports.

## 3. Target Users
The system is designed around **three backend-enforced officer roles** (defined in `backened/auth_service.py`):
- **Village Officer (`village_officer`)**: Scoped strictly to their assigned `village_id`. Manages farmers, adds/updates field observations, views field analysis and recommendations, logs irrigation decisions, and exports village reports.
- **Mandal Officer (`mandal_officer`)**: Scoped strictly to their assigned `mandal_id`. Monitors all villages in their mandal, inspects village-level stress/priority charts, drills down into village farmer lists, and tracks Village Officer field actions/follow-ups.
- **District / State Supervisor (`admin`)**: Has cross-mandal, cross-village visibility (`admin_all`) across the entire hierarchy, including CSV ingestion and ML model retraining/rollback APIs.

*(Note: Individual Farmer self-login is **not** implemented in the current codebase; farmers are managed as agricultural records by officers.)*

## 4. Complete Feature Inventory (Implemented vs. Partial vs. Not Implemented)

### Fully Implemented & Working (Backed by Real APIs + DB)
- **Role-Based Authentication & Session Management**: PBKDF2-HMAC-SHA256 password hashing, HMAC-SHA256 signed JWTs, server-side session revocation (`officer_sessions`), and jurisdiction checks (`assert_village_authorized`, `assert_farmer_authorized`, `assert_field_authorized`).
- **One-Click Demo Login (`POST /api/auth/demo-login`)**: Signs in as `admin_all` (`District Supervisor`) via the **Demo User** button on `#page-login`.
- **ML Crop Stress Prediction (`backened/ml_engine.py`)**: Random Forest Classifier (`Low`, `Moderate`, `High`, `Very High`) and Random Forest Regressor (`stress_index` 0–1) loaded from `crop_stress_models.joblib`.
- **Irrigation Priority & FAO-56 Water Allocation (`ml_engine.py`, `agronomy_service.py`)**: Weighted 0–100 priority score, FAO-56 `ETc = ET0 * Kc` net/gross water requirement (`m³` and litres), 100% relative water allocation across a farmer's plots, and irrigation method recommendations.
- **Live 24h Weather Advisory (`backened/weather_service.py`)**: Fetches real hourly precipitation forecasts from Open-Meteo (with automatic fallback to MET Norway `api.met.no` and IST timestamps).
- **Farmer & Field CRUD + Multi-Crop Registration**: Atomic registration (`POST /api/farmers/register`), observation updates (`POST /api/fields/{field_id}/observations`), and edit/delete endpoints.
- **Officer Field Decisions & Follow-Up Tracking**: Persistent `irrigation_decisions` table (`Accepted`, `Modified`, `Postponed`, `Completed`, `applied_water_m3`, `follow_up_date`).
- **Bilingual UI (English + Telugu) & Light/Dark Mode**: Client-side `I18N` dictionary + backend Telugu localization (`localize_farmer_analysis_te`).
- **PDF & Excel Report Exports (`backened/report_generator.py`)**: Real `.pdf` (`matplotlib.backends.backend_pdf`) and `.xlsx` (`openpyxl`) downloads scoped to the officer's jurisdiction.
- **CSV Ingestion & Model Registry APIs**: `POST /api/ingest/csv`, `GET /api/ingest/logs`, `GET /api/model/status`, `POST /api/model/retrain`, `POST /api/model/rollback`.

### Partially Implemented / Simulated
- **ML Training Dataset (`crop_stress_dataset_synthetic_demo.csv`)**: The 5,000-row dataset used to train `crop_stress_models.joblib` is **synthetic demonstration data**, not live IoT sensor measurements (explicitly disclosed in `model_registry.json` and `assess_data_quality()`).
- **Guntur Demo Rain Alert (`backened/weather_service.py`)**: When `district_name == "guntur"` and live rain is `0 mm`, `weather_service.py` injects a labelled **Demo Rain Alert (Simulated 24h Forecast, 14.5 mm)** so officers/judges can observe rainfall-postponement behavior.
- **Forgot Password (`POST /api/auth/forgot-password`)**: Returns safe administrator-contact guidance rather than sending real reset emails.
- **CSV Ingestion / Model Retrain UI**: Implemented as backend APIs in `app.py`, `csv_ingestion_service.py`, and `model_registry.py`, but there is no dedicated upload/retrain UI page in `frontend/index.html`.

### Not Implemented
- **Self-Service Farmer Login / Farmer Registration Portal** (farmers do not have login credentials).
- **Live IoT / Hardware Sensor Streaming** (observations are entered via forms, SQL seed, or CSV upload).
- **Email / SMS Alert Dispatch** (no SMTP or SMS gateway integration).
- **PostgreSQL Cloud Adapter** (current `database.py` supports MySQL primary + SQLite fallback only).

## 5. High-Level System Architecture

```mermaid
flowchart LR
    U["Officer Browser (HTML/CSS/JS + Chart.js)"] -->|"HTTPS / JSON + Bearer JWT"| F["FastAPI Backend (backened/app.py)"]
    F -->|"StaticFiles /ui"| U
    F -->|"PBKDF2 + JWT + RBAC"| A["auth_service.py"]
    F -->|"KPIs, Charts, Drilldown"| AN["analytics_service.py"]
    AN -->|"Random Forest + FAO-56"| ML["ml_engine.py + crop_stress_models.joblib"]
    AN -->|"Multi-crop Allocation & Telugu"| AG["agronomy_service.py"]
    AN -->|"24h Rainfall Forecast"| W["weather_service.py"]
    W -->|"Primary"| OM["Open-Meteo API"]
    W -->|"Fallback"| MN["MET Norway API"]
    F -->|"PDF / XLSX"| R["report_generator.py"]
    F -->|"Primary"| MY[("MySQL cropcare_db")]
    F -->|"Automatic Fallback"| SQ[("SQLite cropcare_local.db")]
```

## 6. End-to-End Application Workflow
1. **Startup**: `app.py` loads `ml_engine` (`crop_stress_models.joblib`) and mounts `frontend/` at `/ui`.
2. **Entry**: Browser opens `/ui/`, loads `page-home` with `hero-farm.mp4` video background, and navigates to `page-login` on clicking **Login**.
3. **Authentication**: Officer signs in (`POST /api/auth/login`) or clicks **Demo User** (`POST /api/auth/demo-login`), receiving a signed Bearer JWT backed by `officer_sessions`.
4. **Dashboard Hydration**: Frontend calls `GET /api/filters` and `GET /api/dashboard`; backend queries `farmers`, `fields`, `field_observations`, `analysis_reports`, and `irrigation_decisions`, scoping rows to the officer's village/mandal.
5. **Analysis & Action**: Selecting a farmer calls `GET /api/farmers/{id}/analysis` (ML predictions + FAO-56 water requirement + 100% crop allocation + live Open-Meteo/MET Norway forecast). Officers log decisions (`POST /api/fields/{id}/decisions`) or export PDF/Excel reports (`GET /api/reports/export`).
