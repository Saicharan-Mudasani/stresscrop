# 03. Complete Folder & File Architecture

## 1. Repository Folder Tree
```text
crop-stress-project/
├── .gitignore
├── pyrightconfig.json
├── README.md
├── cropcare_db.sql
├── PROJECT_TECHNICAL_BLUEPRINT/          # Audit & blueprint documentation (this folder)
├── backened/                             # Backend FastAPI, ML, DB, and tests (note spelling: "backened")
│   ├── .env                              # Local-only DB/env config (gitignored; never committed)
│   ├── requirements.txt                  # Pinned/listed Python dependencies for Render & local
│   ├── app.py                            # FastAPI entry point, schemas, CORS, static mount, all routes
│   ├── auth_service.py                   # PBKDF2 hashing, HS256 JWT, officer_sessions, RBAC guards
│   ├── database.py                       # MySQL primary + SQLite compatibility wrapper & auto-seeder
│   ├── ml_engine.py                      # Joblib model loader, predictions, priority score, FAO-56 water
│   ├── agronomy_service.py               # Multi-crop ranking, 100% water allocation, Telugu localization
│   ├── analytics_service.py              # Dashboard aggregations, chart series, farmer/field drilldowns
│   ├── weather_service.py                # Open-Meteo + MET Norway 24h rainfall forecast & advisory
│   ├── csv_ingestion_service.py          # Prediction & training CSV validation + data_ingestion_logs
│   ├── model_registry.py                 # Controlled retraining, evaluation gates, archive & rollback
│   ├── model_registry.json               # JSON registry tracking active & archived ML model versions
│   ├── report_generator.py               # PDF (matplotlib) and Excel (openpyxl) report builders
│   ├── train_crop_stress.py              # Standalone ML training & algorithm comparison script
│   ├── test_db.py                        # Quick local database connectivity check script
│   ├── crop_stress_models.joblib         # Active serialized sklearn pipelines + metadata
│   ├── crop_stress_dataset_synthetic_demo.csv  # 5,000-row synthetic training/demo dataset
│   ├── classification_comparison.csv     # Saved classifier benchmark table
│   ├── regression_comparison.csv         # Saved regressor benchmark table
│   ├── crop_stress_irrigation_priority.ipynb   # Exploratory ML notebook
│   ├── cropcare_local.db                 # Auto-created SQLite fallback DB (gitignored)
│   ├── models_archive/                   # Versioned model backups (v1.0.0, v1.1.0)
│   └── tests/
│       └── test_api_integration.py       # Pytest integration suite (7 test functions)
└── frontend/                             # Static SPA served by FastAPI at /ui
    ├── index.html                        # Multi-section SPA markup, drawer, header, modals
    ├── style.css                         # Design tokens, frosted glass, push drawer, dark mode, login split
    ├── script.js                         # State, API client, Chart.js rendering, i18n, auth flow
    ├── vendor/
    │   └── chart.umd.min.js              # Local Chart.js UMD bundle
    └── assets/
        ├── hero-farm.jpg                 # Background farm image & video poster
        └── hero-farm.mp4                 # Looping farm/drone video for Home & Login split pane
```

## 2. File-by-File Breakdown

### Root Configuration & Database Dump
- **`cropcare_db.sql`**: MySQL 8.0 dump defining `cropcare_db` and 8 core tables (`states`, `districts`, `mandals`, `villages`, `farmers`, `fields`, `field_observations`, `analysis_reports`) with seed rows. Used both to initialize MySQL (`SOURCE cropcare_db.sql`) and to auto-seed `cropcare_local.db` in SQLite fallback mode.
- **`pyrightconfig.json`**: Configures Pyright/Pylance (`include: ["backened"]`, `extraPaths`) so editor type-checking resolves backend modules and Python 3.14 site-packages.
- **`.gitignore`**: Prevents `.env`, `*.db`, `__pycache__/`, `.pytest_cache/`, `.venv/`, and `*.pyc` from being committed to GitHub.
- **`README.md`**: Project overview, credentials summary, and local run/test instructions.

### Backend (`backened/`)
- **`app.py`** *(Entry Point)*: Initializes `FastAPI`, mounts `frontend/` at `/ui`, adds `CORSMiddleware` + no-cache headers for `/ui`, defines Pydantic request schemas, manages DB connections via `db_cursor()`, and exposes all `/api/*` and legacy REST endpoints.
- **`database.py`**: Manages `get_connection()`. Attempts MySQL (`DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`); on failure, caches a 60-second retry cooldown and falls back to `_SQLiteCompatConnection` backed by `cropcare_local.db`.
- **`auth_service.py`**: Creates `officer_accounts` and `officer_sessions`, hashes passwords with PBKDF2-HMAC-SHA256, signs/verifies HS256 JWTs, enforces `get_current_officer`, and enforces village/mandal/farmer/field jurisdiction (`assert_*_authorized`).
- **`ml_engine.py`**: Loads `crop_stress_models.joblib` on import, runs `run_stress_prediction()` and `run_batch_stress_predictions()`, computes `calculate_irrigation_priority()`, computes FAO-56 `calculate_water_requirement()`, and extracts `get_contributing_factors()`.
- **`agronomy_service.py`**: Implements multi-crop urgency ranking (`compute_crop_urgency_score`), 100% farm water allocation (`compute_water_allocation`), `recommend_irrigation_method`, `build_simple_farmer_summary`, and Telugu localization (`localize_farmer_analysis_te`).
- **`analytics_service.py`**: Runs SQL joins across geography/farmers/fields/observations/reports, computes KPIs, village comparisons, time-series trends, and farmer multi-crop analysis (`get_farmer_multi_crop_analysis`), calling `ml_engine`, `agronomy_service`, and `weather_service`.
- **`weather_service.py`**: Resolves village/district coordinates (`LOCATION_COORDS` + Open-Meteo Geocoding API fallback), fetches 24h hourly rainfall from Open-Meteo with retry + MET Norway fallback + 10-minute in-memory cache (`_CACHE`), and builds irrigation postponement advisories.
- **`csv_ingestion_service.py`**: Validates uploaded CSVs (`prediction_observations` or `labelled_training`), inserts accepted rows into `field_observations` or saves validated training datasets, and logs outcomes in `data_ingestion_logs`.
- **`model_registry.py`**: Retrains Random Forest models on validated CSVs, enforces quality gates (`min_f1`, `min_r2`), archives versions in `models_archive/`, updates `model_registry.json`, and supports rollback.
- **`report_generator.py`**: Builds downloadable `.pdf` (`PdfPages`) and `.xlsx` (`openpyxl`) reports from `build_dashboard_analytics()` output.
- **`requirements.txt`**: Python dependency manifest used by Render (`pip install -r backened/requirements.txt`) and local installs.

### Frontend (`frontend/`)
- **`index.html`**: Contains all SPA `<section class="page">` views (`page-login`, `page-home`, `page-village`, `page-analyze`, `page-summary`, `page-add-farmer`, `page-mandal`, `page-reports`), navigation drawer `#navDrawer`, persistent header `#appHeader`, and summary modal `#farmerSummaryModalBackdrop`.
- **`style.css`**: Implements the design system, push-drawer layout (`body.drawer-open`), frosted-glass cards (`rgba(255,255,255,0.74)` + `backdrop-filter`), separated farmer table rows (`border-spacing: 0 12px`), 70/30 login split, and `[data-theme="dark"]` overrides.
- **`script.js`**: Central client controller (~2,450 lines) managing `state`, `apiFetch`, authentication, routing (`showPage`), all page renderers, Chart.js instances, bilingual `I18N`, and YouTube irrigation tutorial links.
