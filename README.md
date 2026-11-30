# GramDrishti AI — Crop Stress and Irrigation Priority Decision Support System

Role-based agricultural decision-support web application built for **Village and Mandal Agriculture Officers** (B.Tech II-I KR24 SDC-I). It integrates Random Forest ML crop stress prediction, FAO-56 soil-water balance calculations, 24-hour weather forecasting, contextual irrigation tutorials, officer field follow-ups, and PDF/Excel reporting in **Simple English** and **Telugu (తెలుగు)** with **Light / Dark Mode**.

> **Data & Model Notice:** The Random Forest classifier (`accuracy = 0.912`) and regressor (`R² = 0.835`) in `crop_stress_models.joblib` (`v1.0.0`) are trained on synthetic demonstration data (`crop_stress_dataset_synthetic_demo.csv`, 5,000 rows). Soil hydraulic profiles (`Black`, `Alluvial`, `Loamy`, `Red`, `Sandy`) are provisional FAO-56 class estimates. Predictions and water estimates require field verification before agronomic deployment.

## Architecture & Tech Stack
- **Frontend:** Vanilla HTML5, CSS3, JavaScript (`frontend/index.html`, `style.css`, `script.js`), Chart.js (`vendor/chart.umd.min.js`)
- **Backend:** Python FastAPI (`backened/app.py`), Pydantic validation, PBKDF2-HMAC-SHA256 + HMAC-SHA256 Bearer auth (`auth_service.py`)
- **ML & Agronomy:** Scikit-learn Random Forest (`ml_engine.py`, `model_registry.py`), FAO-56 water balance & 100% crop water allocation (`agronomy_service.py`), Open-Meteo 24h forecast (`weather_service.py`)
- **Database:** MySQL (`cropcare_db`) primary with automatic persistent SQLite fallback (`cropcare_local.db` seeded from `cropcare_db.sql`)
- **Reporting:** PDF (`matplotlib`) and Excel `.xlsx` (`openpyxl`) via `report_generator.py`

## Database Schema
- **Geography:** `states` → `districts` → `mandals` → `villages`
- **Agriculture:** `farmers` → `fields` → `field_observations` → `analysis_reports`
- **Operations & Auth:** `officer_accounts`, `officer_sessions`, `irrigation_decisions` (with `follow_up_date`), `farmer_prediction_history`, `data_ingestion_logs`

## Role-Based Accounts (Seeded Demo Officers)
- **Village Officers** (scoped strictly to assigned village):
  - `vo_aloor` / `Village@123` (Aloor, Chevella Mandal)
  - `vo_shabad` / `Village@123` (Shabad, Chevella Mandal)
  - `vo_kambadur` / `Village@123` (Kambadur, Kalyandurg Mandal)
- **Mandal Officers** (scoped strictly to assigned mandal & its villages):
  - `mo_chevella` / `Mandal@123` (Chevella Mandal)
  - `mo_tenali` / `Mandal@123` (Tenali Mandal)
  - `mo_kalyandurg` / `Mandal@123` (Kalyandurg Mandal)

## Running Locally & Testing
```powershell
cd backened
pip install -r requirements.txt
uvicorn app:app --host 127.0.0.1 --port 8000
```
- **Web UI:** http://127.0.0.1:8000/ui/
- **API Docs:** http://127.0.0.1:8000/docs
- **Run Integration Tests:** `cd backened && pytest -v tests/test_api_integration.py`
