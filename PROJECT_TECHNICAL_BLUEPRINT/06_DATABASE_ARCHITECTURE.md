# 06. Complete Database Architecture

## 1. Database Engines & Connection Strategy (`backened/database.py`)
- **Development Primary Database**: **MySQL 8.0** (`cropcare_db`) hosted locally (`localhost:3306`), connected via `mysql-connector-python`.
- **Automatic Persistent Fallback**: **SQLite 3** (`backened/cropcare_local.db`), automatically created and seeded from `cropcare_db.sql` if MySQL is unreachable (with a 60-second MySQL retry cooldown `_MYSQL_RETRY_AFTER`).
- **Production on Render (Current State)**: Because Render's free web service does not have a local MySQL daemon running and `database.py` does not currently include a PostgreSQL (`DATABASE_URL`) adapter, the live Render deployment currently runs on the **SQLite fallback (`cropcare_local.db`)**, which is **ephemeral across Render container restarts/redeployments** unless a managed external MySQL database is configured via environment variables.
- **Controlled Environment Variables (`backened/.env`)**: `DB_BACKEND` (`auto` | `mysql` | `sqlite`), `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` (`cropcare_db`), `SQLITE_DB_PATH`. *(Actual credentials in `.env` are redacted and gitignored.)*

## 2. Database Tables & Relationships
Core 8 tables from `cropcare_db.sql`, plus 5 operational/auth tables created dynamically by backend services:

1. **`states`** (`state_id` PK, `state_name` UNIQUE) — Top-level state geography.
2. **`districts`** (`district_id` PK, `state_id` FK -> `states`, `district_name`) — Districts within a state.
3. **`mandals`** (`mandal_id` PK, `district_id` FK -> `districts`, `mandal_name`) — Mandals within a district.
4. **`villages`** (`village_id` PK, `mandal_id` FK -> `mandals`, `village_name`) — Villages within a mandal.
5. **`farmers`** (`farmer_id` PK, `farmer_name`, `phone`, `village_id` FK -> `villages`) — Farmer directory records.
6. **`fields`** (`field_id` PK, `farmer_id` FK -> `farmers`, `field_name`, `area_acres`, `crop_type`, `soil_type`, `irrigation_method`, `growth_stage`, `sowing_date`) — Crop plots owned by farmers.
7. **`field_observations`** (`observation_id` PK, `field_id` FK -> `fields`, `observation_date`, `soil_moisture_m3_m3`, `ndvi`, `ndwi`, `temperature_c`, `humidity_pct`, `rainfall_mm`, `et0_mm_day`, `soil_ph`, `soil_organic_carbon_pct`, `nitrogen_kg_ha`, `phosphorus_kg_ha`, `potassium_kg_ha`, `electrical_conductivity_ds_m`, `irrigated_in_last_7_days`, `created_at`) — Soil, weather, and vegetation measurements.
8. **`analysis_reports`** (`report_id` PK, `field_id` FK -> `fields`, `observation_id` FK -> `field_observations`, `predicted_stress_risk`, `predicted_stress_index`, `irrigation_priority_score`, `irrigation_priority_category`, `analyzed_at`) — Stored ML stress & priority results.
9. **`officer_accounts`** (`user_id` PK, `officer_name`, `username` UNIQUE, `email`, `password_hash`, `role`, `assigned_village_id`, `assigned_mandal_id`, `is_active`, `created_at`) — Created by `auth_service.ensure_auth_tables()`.
10. **`officer_sessions`** (`session_id` PK, `user_id`, `expires_at`, `revoked`, `created_at`) — Server-side session revocation store.
11. **`irrigation_decisions`** (`decision_id` PK, `field_id`, `observation_id`, `recommended_water_m3`, `decision_status`, `applied_water_m3`, `officer_notes`, `follow_up_date`, `decided_at`) — Created by `database.ensure_decisions_table()`.
12. **`farmer_prediction_history`** — Created by `analytics_service.py` to log historical farmer-level analysis snapshots.
13. **`data_ingestion_logs`** (`log_id` PK, `filename`, `ingestion_mode`, `total_rows`, `accepted_rows`, `rejected_rows`, `status`, `notes`, `uploaded_at`) — Created by `csv_ingestion_service.ensure_ingestion_table()`.

## 3. Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    states ||--o{ districts : "has"
    districts ||--o{ mandals : "has"
    mandals ||--o{ villages : "has"
    villages ||--o{ farmers : "contains"
    farmers ||--o{ fields : "owns"
    fields ||--o{ field_observations : "records"
    fields ||--o{ analysis_reports : "generates"
    field_observations ||--o{ analysis_reports : "produces"
    fields ||--o{ irrigation_decisions : "logs"
    villages ||--o{ officer_accounts : "assigned_to"
    mandals ||--o{ officer_accounts : "assigned_to"
    officer_accounts ||--o{ officer_sessions : "opens"
```

## 4. Complete Data Flow
`Frontend (script.js fetch)` -> `FastAPI (app.py validates via Pydantic & auth_service)` -> `Service Layer (analytics_service / ml_engine)` -> `database.py (MySQL or SQLite Compat Wrapper)` -> `SQL Query & Commit` -> `Service Layer formats response` -> `FastAPI JSON Response` -> `Frontend DOM + Chart.js update`.
