# 02. Complete Technology Stack (Verified from Source)

Every technology below was verified directly in `backened/requirements.txt`, `backened/*.py`, `frontend/*`, and `pyrightconfig.json`.

## 1. Frontend Technologies
| Technology | Where Used | Responsibility & Communication |
|---|---|---|
| **HTML5** | `frontend/index.html` | Semantic single-page multi-section layout (`page-login`, `page-home`, `page-village`, `page-analyze`, `page-summary`, `page-add-farmer`, `page-mandal`, `page-reports`, plus modals and slide-out drawer). |
| **CSS3 (Custom Properties + Frosted Glass)** | `frontend/style.css` | Defines `:root` and `[data-theme="dark"]` color tokens, push-sidebar transitions, split-screen login, `backdrop-filter: blur(...)` cards, responsive `@media` grids, and print/table styles. |
| **Vanilla JavaScript (ES6+)** | `frontend/script.js` | Manages global `state`, `localStorage` persistence (`gd_auth_token`, `gd_lang`, `gd_theme`), `fetch()` API calls via `apiFetch()`, DOM rendering, pagination, filtering, and bilingual `I18N` switching. |
| **Chart.js (UMD Bundle)** | `frontend/vendor/chart.umd.min.js`, `frontend/script.js` | Self-hosted charting library rendering bar, stacked bar, doughnut, and line charts across Village/Mandal/Analyze/Reports pages without external CDN dependency. |
| **Inline SVG Icons** | `frontend/index.html` | Crisp vector icons for hamburger menu, drawer links, and UI controls (zero external icon font dependency). |

## 2. Backend & API Technologies
| Technology | Where Used | Responsibility & Communication |
|---|---|---|
| **Python 3.14** | `backened/*.py` | Core backend runtime executing FastAPI, ML inference, agronomy calculations, and report generation. |
| **FastAPI** | `backened/app.py`, `auth_service.py`, `ml_engine.py` | REST API framework providing automatic OpenAPI/Swagger (`/docs`), `Depends()` dependency injection, `CORSMiddleware`, `StaticFiles` mounting (`/ui`), and `UploadFile`/`Form` parsing. |
| **Uvicorn** | Local & Render start command | ASGI web server running `app:app`. |
| **Pydantic (`BaseModel`, `Field`)** | `backened/app.py` | Validates JSON request payloads (`LoginRequest`, `ObservationInput`, `FarmerRegistrationInput`, `IrrigationDecisionInput`, etc.) with strict numeric bounds and regex patterns. |
| **python-dotenv** | `backened/database.py` | Loads environment variables from `backened/.env` locally without hardcoding credentials. |
| **python-multipart** | `backened/requirements.txt`, `app.py` (`/api/ingest/csv`) | Required by FastAPI to parse `multipart/form-data` CSV file uploads. |
| **httpx** | `backened/weather_service.py` | Synchronous HTTP client calling Open-Meteo (`api.open-meteo.com`) and MET Norway (`api.met.no`) APIs with timeouts and retries. |

## 3. Database & Storage
| Technology | Where Used | Responsibility & Communication |
|---|---|---|
| **MySQL 8.0 (`mysql-connector-python`)** | `backened/database.py`, `cropcare_db.sql` | Primary relational database (`cropcare_db`) storing geography, farmers, fields, observations, ML reports, officer accounts, sessions, decisions, and ingestion logs. |
| **SQLite 3 (`sqlite3` stdlib)** | `backened/database.py` (`cropcare_local.db`) | Automatic persistent fallback database wrapped by `_SQLiteCompatConnection` and `_SQLiteCompatCursor`, translating MySQL queries/placeholders (`%s` -> `?`) at runtime and seeding from `cropcare_db.sql`. |

## 4. Machine Learning & Data Processing
| Technology | Where Used | Responsibility & Communication |
|---|---|---|
| **Scikit-learn (`1.9.0` pinned)** | `train_crop_stress.py`, `ml_engine.py`, `model_registry.py` | Provides `Pipeline`, `ColumnTransformer`, `SimpleImputer`, `StandardScaler`, `OneHotEncoder`, `RandomForestClassifier`, `RandomForestRegressor`, `GroupShuffleSplit`, `GroupKFold`, `GridSearchCV`. |
| **Joblib** | `train_crop_stress.py`, `ml_engine.py`, `model_registry.py` | Serializes and loads the model bundle (`crop_stress_models.joblib` and `models_archive/*.joblib`). |
| **Pandas & NumPy** | `ml_engine.py`, `analytics_service.py`, `csv_ingestion_service.py` | Tabular feature framing, vectorized priority scoring, CSV ingestion validation, and observation aggregation. |
| **Jupyter Notebook** | `crop_stress_irrigation_priority.ipynb` | Exploratory model training and comparison notebook. |

## 5. Reporting, Security & Testing
| Technology | Where Used | Responsibility & Communication |
|---|---|---|
| **Matplotlib (`Agg` + `PdfPages`)** | `backened/report_generator.py` | Generates multi-page formatted PDF reports streamed as `application/pdf`. |
| **OpenPyXL** | `backened/report_generator.py` | Generates multi-sheet styled Excel workbooks (`.xlsx`) streamed in memory via `BytesIO`. |
| **PBKDF2-HMAC-SHA256 + HMAC-SHA256 (`hashlib`, `hmac`, `secrets`)** | `backened/auth_service.py` | Standard-library cryptographic password hashing (200,000 iterations + 16-byte salt) and custom HS256 JWT signing/verification. |
| **Pytest + FastAPI `TestClient`** | `backened/tests/test_api_integration.py` | End-to-end API integration, RBAC, FAO-56 math, CRUD, and export testing against isolated temporary SQLite databases. |
| **Pyright** | `pyrightconfig.json` | Static Python type checking for `backened/`. |
