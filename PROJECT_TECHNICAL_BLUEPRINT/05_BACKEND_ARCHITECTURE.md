# 05. Complete Backend Architecture

## 1. Entry Point & Initialization (`backened/app.py`)
`backened/app.py` creates the FastAPI application (`title="GramDrishti AI API"`, `version="3.1"`), configures middleware, loads the ML model bundle at import time via `import ml_engine`, and mounts `frontend/` at `/ui` using `StaticFiles(directory=FRONTEND_DIR, html=True)`.

### Middleware
- **`CORSMiddleware`**: Allows `allow_origins=["*"]`, `allow_methods=["*"]`, `allow_headers=["*"]` for local/cloud access.
- **`add_ui_cache_control` (HTTP Middleware)**: Attaches `Cache-Control: no-cache, no-store, must-revalidate` on `/ui` HTML/JS/CSS responses so browsers always receive fresh frontend assets after updates.

## 2. Layered Module Separation
The backend avoids putting SQL and ML logic inside route handlers by delegating to focused modules:
- **`app.py`**: Route registration, Pydantic validation (`LoginRequest`, `CropInput`, `ObservationInput`, `IrrigationDecisionInput`, `FarmerRegistrationInput`, `FarmerCreate/Update`, `FieldCreate/Update`), `Depends(get_current_officer)`, and `_scope_filters_for_officer()`.
- **`database.py`**: Connection factory `get_connection()`, MySQL/SQLite dual-backend abstraction, and `ensure_decisions_table()`.
- **`auth_service.py`**: Authentication, JWT creation/verification, `officer_sessions`, and jurisdiction assertions (`assert_village_authorized`, `assert_farmer_authorized`, `assert_field_authorized`).
- **`analytics_service.py`**: SQL aggregations, chart data builders, and multi-crop farmer analysis orchestration.
- **`ml_engine.py`**: Model loading, single & batch predictions, priority scoring, FAO-56 water calculations, and feature importance extraction.
- **`agronomy_service.py`**: Multi-crop urgency ranking, 100% water allocation, irrigation method selection, plain-language summaries, and Telugu translations.
- **`weather_service.py`**: 24-hour forecast retrieval (Open-Meteo + MET Norway fallback + 10-minute cache) and rainfall-postponement advisories.
- **`csv_ingestion_service.py`**: CSV validation and batch ingestion (`multipart/form-data` via `UploadFile` and `Form`).
- **`model_registry.py`**: Controlled retraining, quality gating, version archiving, and rollback.
- **`report_generator.py`**: Multi-page PDF (`matplotlib`) and multi-sheet Excel (`openpyxl`) binary generation.

## 3. Database Context Helper & Error Handling
`app.py` defines `@contextmanager def db_cursor(dictionary=False, commit=False)` which opens a connection via `get_connection()`, yields `(cursor, connection)`, commits on success if `commit=True`, rolls back on `HTTPException`, `mysql.connector.Error`, or `Exception`, and closes both cursor and connection in `finally`.

Validation errors are handled automatically by Pydantic (`422 Unprocessable Entity`), authorization errors raise `HTTPException(401)` or `HTTPException(403)`, missing resources raise `HTTPException(404)`, and unhandled DB errors raise `HTTPException(500)`.
