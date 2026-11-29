# GramDrishti AI — Crop Stress and Irrigation Priority Decision Support System

Decision-support web application built for **Village and Mandal Agriculture Officers** to inspect registered farmers and fields, run ML + FAO-56 crop stress and water-balance analysis, prioritise irrigation, log farmer decisions, monitor villages under mandals, and export PDF & Excel reports in **Simple English** or **Telugu (తెలుగు)** with **Light / Dark Mode**.

> **Data & Model Notice:** The database (`cropcare_db`) contains farmer, field, and observation records paired with Random Forest models trained on synthetic demonstration data (`crop_stress_dataset_synthetic_demo.csv`, 5,000 rows). Soil hydraulic profiles (`Black`, `Alluvial`, `Loamy`, `Red`, `Sandy`) are provisional FAO-56 class estimates. Predictions and water estimates require field verification before agronomic deployment.

## Key Features
- **Resilient Database Persistence**: Connects to MySQL (`cropcare_db`) when available and automatically falls back to a persistent local SQLite database (`cropcare_local.db`, seeded from `cropcare_db.sql`).
- **Farmer & Field CRUD**: Register new farmers or add plots to existing farmers (with duplicate phone+village guard), edit farmer details, update crop growth stage, delete plots/farmers, and record new field observations.
- **FAO-56 Water Balance & ML Priority**: Combines Random Forest stress classification/regression with soil-specific Field Capacity, Wilting Point, TAW, RAW, `Ks` stress coefficient, Vapor Pressure Deficit (`VPD`), `ETc = ET0 * Kc`, Maturity-stage tapering, and 24-hour Open-Meteo rainfall adjustment.
- **Farmer-in-the-Loop Decision Log**: Record whether the farmer accepted, modified, postponed, or completed irrigation with applied water (`m³`) and notes.
- **Simple English & Telugu (తెలుగు) + Light/Dark Mode**: Full UI and dynamic farmer analysis localization with `localStorage` persistence.
- **Mandal Monitoring & Exports**: Mandal/village stress and priority charts, click-to-drilldown village inspection, and PDF / Excel (`.xlsx`) exports.

## Folder Structure
- `cropcare_db.sql` — MySQL schema & seed data
- `backened/` — FastAPI app (`app.py`), DB layer (`database.py`), ML & FAO-56 engine (`ml_engine.py`), agronomy (`agronomy_service.py`), analytics (`analytics_service.py`), weather (`weather_service.py`), CSV ingestion (`csv_ingestion_service.py`), model registry (`model_registry.py`), reports (`report_generator.py`), and tests (`tests/test_api_integration.py`)
- `frontend/` — Static web UI (`index.html`, `script.js`, `style.css`, `vendor/chart.umd.min.js`, `assets/`)

## Setup & Running Locally

```powershell
cd backened
pip install -r requirements.txt
uvicorn app:app --host 127.0.0.1 --port 8000
```

### Environment Variables (`backened/.env`)
- `DB_BACKEND` — `auto` (default: MySQL with SQLite fallback), `mysql`, or `sqlite`
- `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` — MySQL connection settings

### URLs
- **Web UI:** http://127.0.0.1:8000/ui/
- **API Docs (Swagger):** http://127.0.0.1:8000/docs
- **Health Check:** http://127.0.0.1:8000/health

## Running Tests

```powershell
cd backened
pytest -v tests/test_api_integration.py
```
