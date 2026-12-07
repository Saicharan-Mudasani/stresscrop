# 09. Complete API Documentation (`backened/app.py`)

All endpoints verified directly in `backened/app.py`.

| API Endpoint | HTTP Method | Purpose | Input | Output | Authentication |
|---|---|---|---|---|---|
| `/` | `GET` | Service info & active DB backend | None | JSON status & links (`/ui`, `/docs`) | Public |
| `/health` | `GET` | Health check (DB + ML model) | None | `{status, database, db_backend, model_loaded, model_version}` | Public |
| `/ui/*` | `GET` | Serve static SPA frontend | Static path | HTML / CSS / JS / media assets | Public |
| `/metadata` | `GET` | Model feature schema & valid categories | None | JSON schema, categories, notice | Bearer JWT (`get_current_officer`) |
| `/api/auth/login` | `POST` | Officer sign-in | `{username, password}` | `{access_token, token_type, expires_at, officer}` | Public |
| `/api/auth/demo-login` | `POST` | One-click `admin_all` demo login | None | `{access_token, token_type, expires_at, officer}` | Public |
| `/api/auth/logout` | `POST` | Revoke current session token | Bearer header | `{status, message}` | Bearer JWT |
| `/api/auth/me` | `GET` | Current authenticated officer profile | Bearer header | `{status, officer}` | Bearer JWT |
| `/api/auth/forgot-password` | `POST` | Safe password-reset guidance | `{username}` | `{status, message}` | Public |
| `/api/filters` | `GET` | Jurisdiction-scoped filter options | None | `{mandals, villages, crops, stress_levels, date_bounds}` | Bearer JWT |
| `/api/dashboard` | `GET` | Unified Village/Mandal analytics & directory | Query: `mandal_id`, `village_id`, `crop_type`, `stress_category`, `priority_category`, `date_from`, `date_to` | KPIs, charts, `farmer_directory`, `field_records`, `recent_officer_actions` | Bearer JWT (scoped) |
| `/api/fields/{field_id}/detail` | `GET` | Detailed single-field analysis | Path: `field_id` | Field info, observation, ML prediction, FAO-56 water, factors | Bearer JWT (scoped) |
| `/api/farmers/{farmer_id}/analysis` | `GET` | Multi-crop analysis, 100% allocation & weather | Path: `farmer_id` | Farmer, ranked crops, allocation, weather advisory, `simple_summary`, Telugu (`te`) | Bearer JWT (scoped) |
| `/api/farmers/{farmer_id}/prediction-history` | `GET` | Historical prediction snapshots | Path: `farmer_id`, Query: `limit` | List of historical records | Bearer JWT (scoped) |
| `/api/fields/{field_id}/observations` | `POST` | Record fresh observation + run live ML | Path: `field_id`, Body: `ObservationInput` | Saved observation, report, ML prediction, water rec | Bearer JWT (scoped) |
| `/api/ingest/csv` | `POST` | Ingest prediction or labelled training CSV | Form: `ingestion_mode`, File: `file` | Ingestion summary & accepted/rejected counts | Bearer JWT |
| `/api/ingest/logs` | `GET` | List CSV ingestion audit logs | Query: `limit` | `{status, logs}` | Bearer JWT |
| `/api/model/status` | `GET` | Active ML model & registry history | None | Registry metadata & metrics | Bearer JWT |
| `/api/model/retrain` | `POST` | Retrain & promote if metrics pass gates | Query: `dataset_path`, `min_f1`, `min_r2` | New version metrics & promotion status | Bearer JWT |
| `/api/model/rollback` | `POST` | Roll back active model version | Query: `target_version` | Restored version status | Bearer JWT |
| `/api/farmers/register` | `POST` | Atomically register farmer + field + obs + ML | Body: `FarmerRegistrationInput` | Created IDs + live prediction | Bearer JWT (scoped) |
| `/api/fields/{field_id}/decisions` | `POST` | Log officer irrigation decision & follow-up | Path: `field_id`, Body: `IrrigationDecisionInput` | `{decision_id, decision_status, applied_water_m3, follow_up_date}` | Bearer JWT (scoped) |
| `/api/fields/{field_id}/decisions` | `GET` | List recent irrigation decisions for a field | Path: `field_id`, Query: `limit` | `{decisions}` | Bearer JWT (scoped) |
| `/api/farmers/{farmer_id}` | `PUT` / `DELETE` | Update or delete farmer record | Path: `farmer_id`, Body: `FarmerUpdate` | Status message | Bearer JWT (scoped) |
| `/api/fields/{field_id}` | `PUT` / `DELETE` | Update or delete field record | Path: `field_id`, Body: `FieldUpdate` | Status message | Bearer JWT (scoped) |
| `/api/reports/export` | `GET` | Download PDF or Excel report | Query: `report_type`, `export_format`, filters | Binary `.pdf` or `.xlsx` stream | Bearer JWT (scoped) |
| `/predict` | `POST` | Standalone ML inference on feature dict | Body: `{features: {...}}` | Stress risk, index, priority, factors | Bearer JWT |
| `/areas` | `GET` | Full state/district/mandal/village hierarchy | None | `{total_records, areas}` | Bearer JWT |
| `/farmers` | `GET` / `POST` | List or create farmer records | Body: `FarmerCreate` | Farmer list or `{farmer_id}` | Bearer JWT (scoped) |
| `/fields` | `GET` / `POST` | List or create field records | Query: `farmer_id` / Body: `FieldCreate` | Field list or `{field_id}` | Bearer JWT (scoped) |
| `/farmers/{farmer_id}/fields` | `GET` | List fields for a farmer | Path: `farmer_id` | `{fields}` | Bearer JWT (scoped) |
| `/analyze/{field_id}` | `POST` | Run ML analysis on existing field + new obs | Path: `field_id`, Body: `ObservationInput` | Prediction + saved report | Bearer JWT (scoped) |
| `/reports` | `GET` | Recent analysis reports | Query: `limit` | `{total_reports, reports}` | Bearer JWT (scoped) |
| `/fields/{field_id}/reports` | `GET` | Report history for one field | Path: `field_id` | Field + report history | Bearer JWT (scoped) |
