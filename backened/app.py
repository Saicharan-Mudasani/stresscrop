from contextlib import contextmanager
from datetime import date
import os
from typing import Any, Dict, Iterator, Optional, Tuple

import mysql.connector
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from auth_service import (
    assert_farmer_authorized,
    assert_field_authorized,
    assert_village_authorized,
    authenticate_officer,
    get_current_officer,
    revoke_session,
)

from analytics_service import (
    build_dashboard_analytics,
    get_farmer_multi_crop_analysis,
    get_farmer_prediction_history,
    get_field_detail,
    get_filter_options,
)
from csv_ingestion_service import (
    get_ingestion_logs,
    ingest_prediction_csv,
    ingest_training_csv,
)
from database import ensure_decisions_table, get_connection, get_db_backend
import ml_engine
from ml_engine import (
    BASE_DIR,
    calculate_water_requirement,
    get_model_categories,
    run_stress_prediction,
)
from model_registry import get_model_status, retrain_and_evaluate, rollback_model
from report_generator import generate_excel_report, generate_pdf_report


# ==========================================
# 1. INITIALIZE FASTAPI & CORS
# ==========================================

app = FastAPI(
    title="GramDrishti AI API",
    description="Intelligent Crop Stress Analysis and Irrigation Priority Decision Support System",
    version="3.1",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_ui_cache_control(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/ui") and any(
        request.url.path.endswith(ext) for ext in ("/", ".html", ".js", ".css")
    ):
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return response


if ml_engine.model_loaded:
    print(f"ML models loaded successfully ({ml_engine.active_model_version})!")
else:
    print(f"WARNING: ML model failed to load: {ml_engine.model_load_error}")

FRONTEND_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "frontend"))
if os.path.isdir(FRONTEND_DIR):
    app.mount("/ui", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")


# ==========================================
# 2. DATABASE CONTEXT HELPER
# ==========================================

@contextmanager
def db_cursor(dictionary: bool = False, commit: bool = False) -> Iterator[Tuple[Any, Any]]:
    """Yield a MySQL cursor with automatic commit/rollback and cleanup."""
    connection: Any = None
    cursor: Any = None
    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=dictionary)
        yield cursor, connection
        if commit:
            connection.commit()
    except HTTPException:
        if connection and commit:
            connection.rollback()
        raise
    except mysql.connector.Error as exc:
        if connection and commit:
            connection.rollback()
        raise HTTPException(status_code=500, detail=str(exc))
    except Exception:
        if connection and commit:
            connection.rollback()
        raise
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# ==========================================
# 3. REQUEST SCHEMAS
# ==========================================

class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=150)
    password: str = Field(..., min_length=1, max_length=200)


class ForgotPasswordRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=150)


class CropInput(BaseModel):
    features: Dict[str, Any]


class FarmerCreate(BaseModel):
    farmer_name: str = Field(..., min_length=1, max_length=150)
    phone: str = Field(..., min_length=5, max_length=20)
    village_id: int = Field(..., gt=0)


class FarmerUpdate(BaseModel):
    farmer_name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    phone: Optional[str] = Field(default=None, min_length=5, max_length=20)
    village_id: Optional[int] = Field(default=None, gt=0)


class FieldCreate(BaseModel):
    farmer_id: int = Field(..., gt=0)
    field_name: str = Field(..., min_length=1, max_length=150)
    area_acres: float = Field(..., gt=0)
    crop_type: str = Field(..., min_length=1, max_length=50)
    soil_type: str = Field(..., min_length=1, max_length=50)
    irrigation_method: str = Field(..., min_length=1, max_length=50)
    growth_stage: str = Field(..., min_length=1, max_length=50)


class FieldUpdate(BaseModel):
    field_name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    area_acres: Optional[float] = Field(default=None, gt=0)
    crop_type: Optional[str] = Field(default=None, min_length=1, max_length=50)
    soil_type: Optional[str] = Field(default=None, min_length=1, max_length=50)
    irrigation_method: Optional[str] = Field(default=None, min_length=1, max_length=50)
    growth_stage: Optional[str] = Field(default=None, min_length=1, max_length=50)


class ObservationInput(BaseModel):
    soil_moisture_m3_m3: float = Field(..., ge=0, le=1)
    soil_temperature_c: float = Field(..., ge=-20, le=70)
    air_temperature_c: float = Field(..., ge=-20, le=70)
    relative_humidity_pct: float = Field(..., ge=0, le=100)
    rainfall_mm_day: float = Field(..., ge=0)
    et0_mm_day: float = Field(..., ge=0)
    actual_et_mm_day: float = Field(..., ge=0)
    ndvi: float = Field(..., ge=-1, le=1)
    soil_ph: float = Field(..., ge=0, le=14)
    soil_organic_carbon_pct: float = Field(..., ge=0, le=100)
    nitrogen_kg_ha: float = Field(..., ge=0)
    phosphorus_kg_ha: float = Field(..., ge=0)
    potassium_kg_ha: float = Field(..., ge=0)
    electrical_conductivity_ds_m: float = Field(..., ge=0)
    irrigated_in_last_7_days: bool


class IrrigationDecisionInput(BaseModel):
    decision_status: str = Field(..., pattern="^(Accepted|Modified|Postponed|Completed)$")
    recommended_water_m3: Optional[float] = Field(default=None, ge=0)
    applied_water_m3: Optional[float] = Field(default=None, ge=0)
    observation_id: Optional[int] = Field(default=None, gt=0)
    officer_notes: Optional[str] = Field(default=None, max_length=500)
    follow_up_date: Optional[date] = None


class FarmerRegistrationInput(BaseModel):
    existing_farmer_id: Optional[int] = Field(default=None, gt=0)
    farmer_name: str = Field(..., min_length=1, max_length=150)
    phone: str = Field(..., min_length=5, max_length=20)
    village_id: int = Field(..., gt=0)
    field_name: str = Field(..., min_length=1, max_length=150)
    area_acres: float = Field(..., gt=0)
    crop_type: str = Field(..., min_length=1, max_length=50)
    soil_type: str = Field(..., min_length=1, max_length=50)
    irrigation_method: str = Field(..., min_length=1, max_length=50)
    growth_stage: str = Field(..., min_length=1, max_length=50)
    observation_date: Optional[date] = None
    soil_moisture_m3_m3: float = Field(..., ge=0, le=1)
    soil_temperature_c: float = Field(..., ge=-20, le=70)
    air_temperature_c: float = Field(..., ge=-20, le=70)
    relative_humidity_pct: float = Field(..., ge=0, le=100)
    rainfall_mm_day: float = Field(..., ge=0)
    et0_mm_day: float = Field(..., ge=0)
    actual_et_mm_day: float = Field(..., ge=0)
    ndvi: float = Field(..., ge=-1, le=1)
    soil_ph: float = Field(..., ge=0, le=14)
    soil_organic_carbon_pct: float = Field(..., ge=0, le=100)
    nitrogen_kg_ha: float = Field(..., ge=0)
    phosphorus_kg_ha: float = Field(..., ge=0)
    potassium_kg_ha: float = Field(..., ge=0)
    electrical_conductivity_ds_m: float = Field(..., ge=0)
    irrigated_in_last_7_days: bool


# ==========================================
# 4. HOME, HEALTH & METADATA ENDPOINTS
# ==========================================

@app.get("/")
def home():
    return {
        "message": "Welcome to GramDrishti AI API",
        "status": "success",
        "ui_url": "/ui",
        "docs_url": "/docs",
    }


@app.get("/health")
def health():
    try:
        connection = get_connection()
        connection.close()
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Database connection failed: {str(exc)}",
        )

    if not ml_engine.model_loaded:
        raise HTTPException(
            status_code=503,
            detail=f"ML model unavailable: {ml_engine.model_load_error}",
        )

    return {
        "status": "healthy",
        "database": "connected",
        "db_backend": get_db_backend(),
        "model_loaded": ml_engine.model_loaded,
        "model_version": ml_engine.active_model_version,
        "classifier": "Random Forest",
        "regressor": "Random Forest",
    }


@app.get("/metadata")
def get_metadata(officer: Dict[str, Any] = Depends(get_current_officer)):
    """Return model feature schema and valid categorical values."""
    return {
        "status": "success",
        "model_version": ml_engine.active_model_version,
        "trained_at": ml_engine.active_trained_at,
        "feature_columns": ml_engine.feature_cols,
        "categorical_columns": ml_engine.cat_cols,
        "numerical_columns": ml_engine.num_cols,
        "categories": get_model_categories(),
        "dataset_notice": ml_engine.bundle.get("dataset_notice"),
        "priority_method": ml_engine.bundle.get("priority_method"),
    }


# ==========================================
# 4B. AUTHENTICATION & SESSION ENDPOINTS
# ==========================================

@app.post("/api/auth/login")
def api_login(payload: LoginRequest):
    """Authenticate an officer account and return a signed Bearer token + role/jurisdiction."""
    return authenticate_officer(payload.username, payload.password)


@app.post("/api/auth/demo-login")
def api_demo_login():
    """Sign in directly as the District Supervisor (admin_all) demo user."""
    demo_user = (os.getenv("DEMO_ADMIN_USERNAME") or "admin_all").strip()
    demo_pass = os.getenv("DEMO_ADMIN_PASSWORD") or "Admin@123"
    return authenticate_officer(demo_user, demo_pass)


@app.post("/api/auth/logout")
def api_logout(officer: Dict[str, Any] = Depends(get_current_officer)):
    """Revoke the current officer session token server-side."""
    revoke_session(officer["session_id"])
    return {"status": "success", "message": "Logged out successfully"}


@app.get("/api/auth/me")
def api_auth_me(officer: Dict[str, Any] = Depends(get_current_officer)):
    """Return the currently authenticated officer profile and jurisdiction."""
    return {"status": "success", "officer": officer}


@app.post("/api/auth/forgot-password")
def api_forgot_password(payload: ForgotPasswordRequest):
    """Provide safe password-reset guidance without leaking whether an account exists."""
    return {
        "status": "success",
        "message": (
            f"If an active officer account matches '{payload.username.strip()}', "
            "please contact your Mandal or District Administrator to issue a verified password reset."
        ),
    }


def _scope_filters_for_officer(
    officer: Dict[str, Any],
    mandal_id: Optional[int],
    village_id: Optional[int],
) -> Tuple[Optional[int], Optional[int]]:
    """Enforce role-based mandal/village jurisdiction on analytics and report queries."""
    role = officer["role"]
    if role == "admin":
        return mandal_id, village_id
    if role == "village_officer":
        assigned_v = officer["assigned_village_id"]
        if village_id is not None and village_id != assigned_v:
            raise HTTPException(status_code=403, detail="Access denied: village is outside your assignment")
        if mandal_id is not None and mandal_id != officer["assigned_mandal_id"]:
            raise HTTPException(status_code=403, detail="Access denied: mandal is outside your assignment")
        return officer["assigned_mandal_id"], assigned_v

    if role == "mandal_officer":
        assigned_m = officer["assigned_mandal_id"]
        if mandal_id is not None and mandal_id != assigned_m:
            raise HTTPException(status_code=403, detail="Access denied: mandal is outside your assignment")
        if village_id is not None:
            assert_village_authorized(officer, village_id)
        return assigned_m, village_id

    raise HTTPException(status_code=403, detail="Unauthorized role")


# ==========================================
# 5. GRAMDRISHTI AI OFFICER ANALYTICS, REGISTRATION & EXPORTS
# ==========================================

@app.get("/api/filters")
def api_filters(officer: Dict[str, Any] = Depends(get_current_officer)):
    """Return mandals, villages, crops, stress levels, and observation date bounds scoped to officer jurisdiction."""
    opts = get_filter_options()
    if officer["role"] == "village_officer":
        vid = officer["assigned_village_id"]
        mid = officer["assigned_mandal_id"]
        opts["villages"] = [v for v in opts["villages"] if v["village_id"] == vid]
        opts["mandals"] = [m for m in opts["mandals"] if m["mandal_id"] == mid]
    elif officer["role"] == "mandal_officer":
        mid = officer["assigned_mandal_id"]
        opts["villages"] = [v for v in opts["villages"] if v["mandal_id"] == mid]
        opts["mandals"] = [m for m in opts["mandals"] if m["mandal_id"] == mid]
    return opts


@app.get("/api/dashboard")
def api_dashboard(
    mandal_id: Optional[int] = Query(default=None, gt=0),
    village_id: Optional[int] = Query(default=None, gt=0),
    crop_type: Optional[str] = Query(default=None),
    stress_category: Optional[str] = Query(default=None),
    priority_category: Optional[str] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    officer: Dict[str, Any] = Depends(get_current_officer),
):
    """Unified officer analytics endpoint scoped to the authenticated officer's jurisdiction."""
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=422, detail="date_from cannot be after date_to")
    scoped_m, scoped_v = _scope_filters_for_officer(officer, mandal_id, village_id)
    return build_dashboard_analytics(
        mandal_id=scoped_m,
        village_id=scoped_v,
        crop_type=crop_type,
        stress_category=stress_category,
        priority_category=priority_category,
        date_from=date_from,
        date_to=date_to,
    )


@app.get("/api/fields/{field_id}/detail")
def api_field_detail(field_id: int, officer: Dict[str, Any] = Depends(get_current_officer)):
    """Return complete farmer/field metadata, ML stress analysis, water quantity, and history."""
    assert_field_authorized(officer, field_id)
    detail = get_field_detail(field_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Field not found")
    return detail


@app.get("/api/farmers/{farmer_id}/analysis")
def api_farmer_multi_crop_analysis(
    farmer_id: int,
    field_id: Optional[int] = Query(default=None, gt=0),
    lang: str = Query(default="en", pattern="^(en|te)$"),
    rain_override_mm: Optional[float] = Query(default=None, ge=0, le=200),
    officer: Dict[str, Any] = Depends(get_current_officer),
):
    """Return multi-crop ML analysis, urgency ranking, water allocation %, 24h forecast, and methods for a farmer."""
    assert_farmer_authorized(officer, farmer_id)
    if field_id is not None:
        assert_field_authorized(officer, field_id)
    result = get_farmer_multi_crop_analysis(
        farmer_id,
        selected_field_id=field_id,
        lang=lang,
        rain_override_mm=rain_override_mm,
    )
    if not result:
        raise HTTPException(status_code=404, detail="Farmer not found")
    return result


@app.get("/api/farmers/{farmer_id}/prediction-history")
def api_farmer_prediction_history(
    farmer_id: int,
    limit: int = Query(default=30, ge=1, le=200),
    officer: Dict[str, Any] = Depends(get_current_officer),
):
    """Return prediction history with model_version and timestamps for a farmer."""
    assert_farmer_authorized(officer, farmer_id)
    return {
        "status": "success",
        "farmer_id": farmer_id,
        "history": get_farmer_prediction_history(farmer_id, limit=limit),
    }


@app.post("/api/fields/{field_id}/observations")
def add_field_observation(
    field_id: int,
    observation: ObservationInput,
    officer: Dict[str, Any] = Depends(get_current_officer),
):
    """Record a fresh agricultural observation for an existing field and return live ML prediction."""
    assert_field_authorized(officer, field_id)
    return analyze_field(field_id, observation, officer=officer)


@app.post("/api/ingest/csv")
async def api_ingest_csv(
    ingestion_mode: str = Form(default="prediction_observations"),
    file: UploadFile = File(...),
    officer: Dict[str, Any] = Depends(get_current_officer),
):
    """Ingest a CSV file either as new prediction observations or as a validated labelled training dataset."""
    if ingestion_mode not in {"prediction_observations", "labelled_training"}:
        raise HTTPException(
            status_code=422,
            detail="ingestion_mode must be 'prediction_observations' or 'labelled_training'",
        )
    content = await file.read()
    try:
        if ingestion_mode == "labelled_training":
            return ingest_training_csv(content, file.filename or "training.csv")
        return ingest_prediction_csv(content, file.filename or "observations.csv")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.get("/api/ingest/logs")
def api_ingest_logs(limit: int = Query(default=30, ge=1, le=100), officer: Dict[str, Any] = Depends(get_current_officer)):
    return {"status": "success", "logs": get_ingestion_logs(limit=limit)}


@app.get("/api/model/status")
def api_model_status(officer: Dict[str, Any] = Depends(get_current_officer)):
    return get_model_status()


@app.post("/api/model/retrain")
def api_model_retrain(
    dataset_path: Optional[str] = Query(default=None),
    min_f1: float = Query(default=0.75, ge=0.0, le=1.0),
    min_r2: float = Query(default=0.65, ge=0.0, le=1.0),
    officer: Dict[str, Any] = Depends(get_current_officer),
):
    try:
        return retrain_and_evaluate(dataset_path=dataset_path, min_f1=min_f1, min_r2=min_r2)
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.post("/api/model/rollback")
def api_model_rollback(
    target_version: Optional[str] = Query(default=None),
    officer: Dict[str, Any] = Depends(get_current_officer),
):
    try:
        return rollback_model(target_version=target_version)
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.post("/api/farmers/register")
def register_farmer_with_field(
    payload: FarmerRegistrationInput,
    officer: Dict[str, Any] = Depends(get_current_officer),
):
    """Register a new farmer, field, initial observation, and ML analysis report atomically."""
    assert_village_authorized(officer, payload.village_id)
    if payload.existing_farmer_id is not None:
        assert_farmer_authorized(officer, payload.existing_farmer_id)
    with db_cursor(dictionary=True, commit=True) as (cursor, _):
        cursor.execute("""
            SELECT v.village_id, v.village_name, d.district_name AS district, s.state_name AS state
            FROM villages v
            JOIN mandals m ON v.mandal_id = m.mandal_id
            JOIN districts d ON m.district_id = d.district_id
            JOIN states s ON d.state_id = s.state_id
            WHERE v.village_id = %s
        """, (payload.village_id,))
        loc = cursor.fetchone()
        if not loc:
            raise HTTPException(status_code=404, detail="Selected village not found")

        features = {
            "state": loc["state"],
            "district": loc["district"],
            "crop_type": payload.crop_type.strip(),
            "soil_type": payload.soil_type.strip(),
            "irrigation_method": payload.irrigation_method.strip(),
            "growth_stage": payload.growth_stage.strip(),
            "soil_moisture_m3_m3": payload.soil_moisture_m3_m3,
            "soil_temperature_c": payload.soil_temperature_c,
            "air_temperature_c": payload.air_temperature_c,
            "relative_humidity_pct": payload.relative_humidity_pct,
            "rainfall_mm_day": payload.rainfall_mm_day,
            "et0_mm_day": payload.et0_mm_day,
            "actual_et_mm_day": payload.actual_et_mm_day,
            "ndvi": payload.ndvi,
            "soil_ph": payload.soil_ph,
            "soil_organic_carbon_pct": payload.soil_organic_carbon_pct,
            "nitrogen_kg_ha": payload.nitrogen_kg_ha,
            "phosphorus_kg_ha": payload.phosphorus_kg_ha,
            "potassium_kg_ha": payload.potassium_kg_ha,
            "electrical_conductivity_ds_m": payload.electrical_conductivity_ds_m,
            "irrigated_in_last_7_days": payload.irrigated_in_last_7_days,
        }
        prediction = run_stress_prediction(features)
        water_rec = calculate_water_requirement(
            area_acres=payload.area_acres,
            soil_moisture_m3_m3=payload.soil_moisture_m3_m3,
            et0_mm_day=payload.et0_mm_day,
            actual_et_mm_day=payload.actual_et_mm_day,
            rainfall_mm_day=payload.rainfall_mm_day,
            priority_category=prediction["irrigation_priority_category"],
            crop_type=payload.crop_type.strip(),
            growth_stage=payload.growth_stage.strip(),
            irrigation_method=payload.irrigation_method.strip(),
            soil_type=payload.soil_type.strip(),
        )

        if payload.existing_farmer_id is not None:
            cursor.execute("SELECT farmer_id FROM farmers WHERE farmer_id = %s", (payload.existing_farmer_id,))
            existing = cursor.fetchone()
            if not existing:
                raise HTTPException(status_code=404, detail="Selected existing farmer not found")
            farmer_id = payload.existing_farmer_id
        else:
            cursor.execute(
                "SELECT farmer_id, farmer_name FROM farmers WHERE phone = %s AND village_id = %s",
                (payload.phone.strip(), payload.village_id),
            )
            dup = cursor.fetchone()
            if dup:
                raise HTTPException(
                    status_code=409,
                    detail=f"Farmer '{dup['farmer_name']}' with this phone number is already registered in this village. Use 'Existing Farmer' mode to add another field.",
                )
            cursor.execute(
                "INSERT INTO farmers (farmer_name, phone, village_id) VALUES (%s, %s, %s)",
                (payload.farmer_name.strip(), payload.phone.strip(), payload.village_id),
            )
            farmer_id = cursor.lastrowid

        cursor.execute("""
            INSERT INTO fields (
                farmer_id, field_name, area_acres, crop_type,
                soil_type, irrigation_method, growth_stage
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (
            farmer_id,
            payload.field_name.strip(),
            payload.area_acres,
            payload.crop_type.strip(),
            payload.soil_type.strip(),
            payload.irrigation_method.strip(),
            payload.growth_stage.strip(),
        ))
        field_id = cursor.lastrowid

        obs_date = payload.observation_date or date.today()
        cursor.execute("""
            INSERT INTO field_observations (
                field_id, observation_date, soil_moisture_m3_m3,
                soil_temperature_c, air_temperature_c, relative_humidity_pct,
                rainfall_mm_day, et0_mm_day, actual_et_mm_day, ndvi,
                soil_ph, soil_organic_carbon_pct, nitrogen_kg_ha,
                phosphorus_kg_ha, potassium_kg_ha,
                electrical_conductivity_ds_m, irrigated_in_last_7_days
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            field_id,
            obs_date,
            payload.soil_moisture_m3_m3,
            payload.soil_temperature_c,
            payload.air_temperature_c,
            payload.relative_humidity_pct,
            payload.rainfall_mm_day,
            payload.et0_mm_day,
            payload.actual_et_mm_day,
            payload.ndvi,
            payload.soil_ph,
            payload.soil_organic_carbon_pct,
            payload.nitrogen_kg_ha,
            payload.phosphorus_kg_ha,
            payload.potassium_kg_ha,
            payload.electrical_conductivity_ds_m,
            int(payload.irrigated_in_last_7_days),
        ))
        observation_id = cursor.lastrowid

        cursor.execute("""
            INSERT INTO analysis_reports (
                field_id, observation_id, predicted_stress_risk,
                predicted_stress_index, irrigation_priority_score,
                irrigation_priority_category
            )
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (
            field_id,
            observation_id,
            prediction["predicted_stress_risk"],
            prediction["predicted_stress_index"],
            prediction["irrigation_priority_score"],
            prediction["irrigation_priority_category"],
        ))
        report_id = cursor.lastrowid

        return {
            "status": "success",
            "message": "Farmer, field, observation, and ML analysis saved successfully",
            "farmer_id": farmer_id,
            "farmer_code": f"F{farmer_id:03d}",
            "farmer_alt_code": f"FRM-{farmer_id:03d}",
            "field_id": field_id,
            "field_code": f"FLD-{field_id:03d}",
            "observation_id": observation_id,
            "report_id": report_id,
            "water_recommendation": water_rec,
            **prediction,
        }


@app.post("/api/fields/{field_id}/decisions")
def record_irrigation_decision(
    field_id: int,
    payload: IrrigationDecisionInput,
    officer: Dict[str, Any] = Depends(get_current_officer),
):
    """Record a Farmer-in-the-Loop / Officer irrigation decision for a field."""
    assert_field_authorized(officer, field_id)
    with db_cursor(dictionary=True, commit=True) as (cursor, conn):
        ensure_decisions_table(conn)
        cursor.execute("SELECT field_id FROM fields WHERE field_id = %s", (field_id,))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Field not found")

        cursor.execute("""
            INSERT INTO irrigation_decisions (
                field_id, observation_id, recommended_water_m3,
                decision_status, applied_water_m3, officer_notes, follow_up_date
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (
            field_id,
            payload.observation_id,
            payload.recommended_water_m3,
            payload.decision_status,
            payload.applied_water_m3,
            payload.officer_notes.strip() if payload.officer_notes else None,
            payload.follow_up_date,
        ))
        decision_id = cursor.lastrowid
        return {
            "status": "success",
            "message": f"Irrigation decision ({payload.decision_status}) saved.",
            "decision_id": decision_id,
            "field_id": field_id,
            "decision_status": payload.decision_status,
            "applied_water_m3": payload.applied_water_m3,
            "follow_up_date": str(payload.follow_up_date) if payload.follow_up_date else None,
        }


@app.get("/api/fields/{field_id}/decisions")
def list_irrigation_decisions(
    field_id: int,
    limit: int = Query(default=10, ge=1, le=50),
    officer: Dict[str, Any] = Depends(get_current_officer),
):
    """Return recent Farmer-in-the-Loop irrigation decisions for a field."""
    assert_field_authorized(officer, field_id)
    with db_cursor(dictionary=True) as (cursor, conn):
        ensure_decisions_table(conn)
        cursor.execute("""
            SELECT decision_id, field_id, observation_id, recommended_water_m3,
                   decision_status, applied_water_m3, officer_notes, follow_up_date, decided_at
            FROM irrigation_decisions
            WHERE field_id = %s
            ORDER BY decision_id DESC
            LIMIT %s
        """, (field_id, limit))
        rows = cursor.fetchall()
        for r in rows:
            if r.get("recommended_water_m3") is not None:
                r["recommended_water_m3"] = float(r["recommended_water_m3"])
            if r.get("applied_water_m3") is not None:
                r["applied_water_m3"] = float(r["applied_water_m3"])
            if r.get("follow_up_date") is not None:
                r["follow_up_date"] = str(r["follow_up_date"])
            if r.get("decided_at") is not None:
                r["decided_at"] = str(r["decided_at"])
        return {"status": "success", "field_id": field_id, "decisions": rows}


@app.put("/api/farmers/{farmer_id}")
def update_farmer(
    farmer_id: int,
    payload: FarmerUpdate,
    officer: Dict[str, Any] = Depends(get_current_officer),
):
    """Update a farmer's name, phone, or village."""
    assert_farmer_authorized(officer, farmer_id)
    if payload.village_id is not None:
        assert_village_authorized(officer, payload.village_id)
    with db_cursor(dictionary=True, commit=True) as (cursor, _):
        cursor.execute("SELECT farmer_id, farmer_name, phone, village_id FROM farmers WHERE farmer_id = %s", (farmer_id,))
        existing = cursor.fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Farmer not found")

        new_name = payload.farmer_name.strip() if payload.farmer_name is not None else existing["farmer_name"]
        new_phone = payload.phone.strip() if payload.phone is not None else existing["phone"]
        new_village = payload.village_id if payload.village_id is not None else existing["village_id"]

        cursor.execute("SELECT village_id FROM villages WHERE village_id = %s", (new_village,))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Village not found")

        cursor.execute(
            "UPDATE farmers SET farmer_name = %s, phone = %s, village_id = %s WHERE farmer_id = %s",
            (new_name, new_phone, new_village, farmer_id),
        )
        return {"status": "success", "message": "Farmer updated successfully", "farmer_id": farmer_id}


@app.delete("/api/farmers/{farmer_id}")
def delete_farmer(farmer_id: int, officer: Dict[str, Any] = Depends(get_current_officer)):
    """Delete a farmer and cascade-remove their fields and observations."""
    assert_farmer_authorized(officer, farmer_id)
    with db_cursor(dictionary=True, commit=True) as (cursor, _):
        cursor.execute("SELECT farmer_id FROM farmers WHERE farmer_id = %s", (farmer_id,))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Farmer not found")
        cursor.execute("DELETE FROM farmers WHERE farmer_id = %s", (farmer_id,))
        return {"status": "success", "message": "Farmer deleted successfully", "farmer_id": farmer_id}


@app.put("/api/fields/{field_id}")
def update_field(
    field_id: int,
    payload: FieldUpdate,
    officer: Dict[str, Any] = Depends(get_current_officer),
):
    """Update a field's name, area, crop, soil, irrigation method, or growth stage."""
    assert_field_authorized(officer, field_id)
    with db_cursor(dictionary=True, commit=True) as (cursor, _):
        cursor.execute("SELECT * FROM fields WHERE field_id = %s", (field_id,))
        existing = cursor.fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Field not found")

        cursor.execute("""
            UPDATE fields
            SET field_name = %s, area_acres = %s, crop_type = %s,
                soil_type = %s, irrigation_method = %s, growth_stage = %s
            WHERE field_id = %s
        """, (
            payload.field_name.strip() if payload.field_name is not None else existing["field_name"],
            payload.area_acres if payload.area_acres is not None else existing["area_acres"],
            payload.crop_type.strip() if payload.crop_type is not None else existing["crop_type"],
            payload.soil_type.strip() if payload.soil_type is not None else existing["soil_type"],
            payload.irrigation_method.strip() if payload.irrigation_method is not None else existing["irrigation_method"],
            payload.growth_stage.strip() if payload.growth_stage is not None else existing["growth_stage"],
            field_id,
        ))
        return {"status": "success", "message": "Field updated successfully", "field_id": field_id}


@app.delete("/api/fields/{field_id}")
def delete_field(field_id: int, officer: Dict[str, Any] = Depends(get_current_officer)):
    """Delete a field/plot and its associated observations."""
    assert_field_authorized(officer, field_id)
    with db_cursor(dictionary=True, commit=True) as (cursor, _):
        cursor.execute("SELECT field_id FROM fields WHERE field_id = %s", (field_id,))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Field not found")
        cursor.execute("DELETE FROM fields WHERE field_id = %s", (field_id,))
        return {"status": "success", "message": "Field deleted successfully", "field_id": field_id}


def _resolve_location_label(mandal_id: Optional[int], village_id: Optional[int]) -> str:
    opts = get_filter_options()
    if village_id is not None:
        v = next((x for x in opts["villages"] if x["village_id"] == village_id), None)
        if v:
            return f"{v['village_name']} Village ({v['mandal_name']} Mandal)"
    if mandal_id is not None:
        m = next((x for x in opts["mandals"] if x["mandal_id"] == mandal_id), None)
        if m:
            return f"{m['mandal_name']} Mandal ({m['district_name']})"
    return "All Mandals & Villages"


@app.get("/api/reports/export")
def api_export_report(
    report_type: str = Query(
        default="village",
        pattern="^(village|farmer|crop|irrigation|comparison|mandal|historical)$",
    ),
    export_format: str = Query(default="pdf", pattern="^(pdf|excel)$"),
    mandal_id: Optional[int] = Query(default=None, gt=0),
    village_id: Optional[int] = Query(default=None, gt=0),
    crop_type: Optional[str] = Query(default=None),
    stress_category: Optional[str] = Query(default=None),
    priority_category: Optional[str] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    officer: Dict[str, Any] = Depends(get_current_officer),
):
    """Generate and stream downloadable PDF or Excel reports scoped to officer jurisdiction."""
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=422, detail="date_from cannot be after date_to")

    scoped_m, scoped_v = _scope_filters_for_officer(officer, mandal_id, village_id)
    analytics = build_dashboard_analytics(
        mandal_id=scoped_m,
        village_id=scoped_v,
        crop_type=crop_type,
        stress_category=stress_category,
        priority_category=priority_category,
        date_from=date_from,
        date_to=date_to,
    )
    location_label = _resolve_location_label(scoped_m, scoped_v)
    stamp = date.today().isoformat()

    if export_format == "excel":
        payload = generate_excel_report(analytics, report_type, location_label)
        filename = f"gramdrishti_{report_type}_report_{stamp}.xlsx"
        return Response(
            content=payload,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    payload = generate_pdf_report(analytics, report_type, location_label)
    filename = f"gramdrishti_{report_type}_report_{stamp}.pdf"
    return Response(
        content=payload,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ==========================================
# 6. STANDALONE PREDICTION & EXISTING CRUD ENDPOINTS
# ==========================================

@app.post("/predict")
def predict_crop_stress(input_data: CropInput, officer: Dict[str, Any] = Depends(get_current_officer)):
    try:
        result = run_stress_prediction(input_data.features)
        return {"status": "success", **result}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/areas")
def get_areas(officer: Dict[str, Any] = Depends(get_current_officer)):
    with db_cursor(dictionary=True) as (cursor, _):
        cursor.execute("""
            SELECT
                s.state_id, s.state_name,
                d.district_id, d.district_name,
                m.mandal_id, m.mandal_name,
                v.village_id, v.village_name
            FROM states s
            LEFT JOIN districts d ON s.state_id = d.state_id
            LEFT JOIN mandals m ON d.district_id = m.district_id
            LEFT JOIN villages v ON m.mandal_id = v.mandal_id
            ORDER BY s.state_name, d.district_name,
                     m.mandal_name, v.village_name
        """)
        areas = cursor.fetchall()
        return {
            "status": "success",
            "total_records": len(areas),
            "areas": areas,
        }


@app.get("/farmers")
def get_farmers(officer: Dict[str, Any] = Depends(get_current_officer)):
    with db_cursor(dictionary=True) as (cursor, _):
        where_sql = ""
        params: tuple = ()
        if officer["role"] == "village_officer":
            where_sql = "WHERE v.village_id = %s"
            params = (officer["assigned_village_id"],)
        elif officer["role"] == "mandal_officer":
            where_sql = "WHERE m.mandal_id = %s"
            params = (officer["assigned_mandal_id"],)
        cursor.execute(f"""
            SELECT
                f.farmer_id, f.farmer_name, f.phone,
                v.village_id, v.village_name,
                m.mandal_name, d.district_name, s.state_name,
                COUNT(fl.field_id) AS total_fields
            FROM farmers f
            JOIN villages v ON f.village_id = v.village_id
            JOIN mandals m ON v.mandal_id = m.mandal_id
            JOIN districts d ON m.district_id = d.district_id
            JOIN states s ON d.state_id = s.state_id
            LEFT JOIN fields fl ON f.farmer_id = fl.farmer_id
            {where_sql}
            GROUP BY
                f.farmer_id, f.farmer_name, f.phone,
                v.village_id, v.village_name, m.mandal_name,
                d.district_name, s.state_name
            ORDER BY f.farmer_name
        """, params)
        farmers = cursor.fetchall()
        return {
            "status": "success",
            "total_farmers": len(farmers),
            "farmers": farmers,
        }


@app.post("/farmers")
def create_farmer(farmer: FarmerCreate, officer: Dict[str, Any] = Depends(get_current_officer)):
    assert_village_authorized(officer, farmer.village_id)
    with db_cursor(commit=True) as (cursor, _):
        cursor.execute("SELECT village_id FROM villages WHERE village_id = %s", (farmer.village_id,))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Village not found")

        cursor.execute(
            "INSERT INTO farmers (farmer_name, phone, village_id) VALUES (%s, %s, %s)",
            (farmer.farmer_name.strip(), farmer.phone.strip(), farmer.village_id),
        )
        return {
            "status": "success",
            "message": "Farmer registered successfully",
            "farmer_id": cursor.lastrowid,
        }


@app.get("/fields")
def get_all_fields(
    farmer_id: Optional[int] = Query(default=None, gt=0),
    officer: Dict[str, Any] = Depends(get_current_officer),
):
    if farmer_id is not None:
        assert_farmer_authorized(officer, farmer_id)
    with db_cursor(dictionary=True) as (cursor, _):
        query = """
            SELECT
                fl.field_id, fl.farmer_id, f.farmer_name,
                fl.field_name, fl.area_acres, fl.crop_type,
                fl.soil_type, fl.irrigation_method, fl.growth_stage,
                v.village_name, m.mandal_name,
                d.district_name AS district, s.state_name AS state
            FROM fields fl
            JOIN farmers f ON fl.farmer_id = f.farmer_id
            JOIN villages v ON f.village_id = v.village_id
            JOIN mandals m ON v.mandal_id = m.mandal_id
            JOIN districts d ON m.district_id = d.district_id
            JOIN states s ON d.state_id = s.state_id
        """
        clauses = []
        params_list = []
        if officer["role"] == "village_officer":
            clauses.append("v.village_id = %s")
            params_list.append(officer["assigned_village_id"])
        elif officer["role"] == "mandal_officer":
            clauses.append("m.mandal_id = %s")
            params_list.append(officer["assigned_mandal_id"])
        if farmer_id is not None:
            clauses.append("fl.farmer_id = %s")
            params_list.append(farmer_id)
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY fl.field_id DESC"
        cursor.execute(query, tuple(params_list))
        fields = cursor.fetchall()
        return {
            "status": "success",
            "total_fields": len(fields),
            "fields": fields,
        }


@app.get("/farmers/{farmer_id}/fields")
def get_farmer_fields(farmer_id: int, officer: Dict[str, Any] = Depends(get_current_officer)):
    assert_farmer_authorized(officer, farmer_id)
    with db_cursor(dictionary=True) as (cursor, _):
        cursor.execute("""
            SELECT
                fl.field_id, fl.farmer_id, fl.field_name, fl.area_acres,
                fl.crop_type, fl.soil_type, fl.irrigation_method, fl.growth_stage,
                d.district_name AS district, s.state_name AS state
            FROM fields fl
            JOIN farmers f ON fl.farmer_id = f.farmer_id
            JOIN villages v ON f.village_id = v.village_id
            JOIN mandals m ON v.mandal_id = m.mandal_id
            JOIN districts d ON m.district_id = d.district_id
            JOIN states s ON d.state_id = s.state_id
            WHERE fl.farmer_id = %s
            ORDER BY fl.field_id DESC
        """, (farmer_id,))
        fields = cursor.fetchall()
        return {
            "status": "success",
            "farmer_id": farmer_id,
            "total_fields": len(fields),
            "fields": fields,
        }


@app.post("/fields")
def create_field(field: FieldCreate, officer: Dict[str, Any] = Depends(get_current_officer)):
    assert_farmer_authorized(officer, field.farmer_id)
    with db_cursor(commit=True) as (cursor, _):
        cursor.execute("SELECT farmer_id FROM farmers WHERE farmer_id = %s", (field.farmer_id,))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Farmer not found")

        cursor.execute("""
            INSERT INTO fields (
                farmer_id, field_name, area_acres, crop_type,
                soil_type, irrigation_method, growth_stage
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (
            field.farmer_id,
            field.field_name.strip(),
            field.area_acres,
            field.crop_type.strip(),
            field.soil_type.strip(),
            field.irrigation_method.strip(),
            field.growth_stage.strip(),
        ))
        return {
            "status": "success",
            "message": "Field created successfully",
            "field_id": cursor.lastrowid,
        }


@app.post("/analyze/{field_id}")
def analyze_field(
    field_id: int,
    observation: ObservationInput,
    officer: Dict[str, Any] = Depends(get_current_officer),
):
    assert_field_authorized(officer, field_id)
    with db_cursor(dictionary=True, commit=True) as (cursor, _):
        cursor.execute("""
            SELECT
                s.state_name AS state,
                d.district_name AS district,
                fl.crop_type, fl.soil_type,
                fl.irrigation_method, fl.growth_stage
            FROM fields fl
            JOIN farmers f ON fl.farmer_id = f.farmer_id
            JOIN villages v ON f.village_id = v.village_id
            JOIN mandals m ON v.mandal_id = m.mandal_id
            JOIN districts d ON m.district_id = d.district_id
            JOIN states s ON d.state_id = s.state_id
            WHERE fl.field_id = %s
        """, (field_id,))
        field_data = cursor.fetchone()
        if not field_data:
            raise HTTPException(status_code=404, detail="Field not found")

        features = {**field_data, **observation.model_dump()}
        prediction = run_stress_prediction(features)

        cursor.execute("""
            INSERT INTO field_observations (
                field_id, observation_date, soil_moisture_m3_m3,
                soil_temperature_c, air_temperature_c, relative_humidity_pct,
                rainfall_mm_day, et0_mm_day, actual_et_mm_day, ndvi,
                soil_ph, soil_organic_carbon_pct, nitrogen_kg_ha,
                phosphorus_kg_ha, potassium_kg_ha,
                electrical_conductivity_ds_m, irrigated_in_last_7_days
            )
            VALUES (
                %s, CURDATE(), %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
            )
        """, (
            field_id,
            observation.soil_moisture_m3_m3,
            observation.soil_temperature_c,
            observation.air_temperature_c,
            observation.relative_humidity_pct,
            observation.rainfall_mm_day,
            observation.et0_mm_day,
            observation.actual_et_mm_day,
            observation.ndvi,
            observation.soil_ph,
            observation.soil_organic_carbon_pct,
            observation.nitrogen_kg_ha,
            observation.phosphorus_kg_ha,
            observation.potassium_kg_ha,
            observation.electrical_conductivity_ds_m,
            int(observation.irrigated_in_last_7_days),
        ))
        observation_id = cursor.lastrowid

        cursor.execute("""
            INSERT INTO analysis_reports (
                field_id, observation_id, predicted_stress_risk,
                predicted_stress_index, irrigation_priority_score,
                irrigation_priority_category
            )
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (
            field_id,
            observation_id,
            prediction["predicted_stress_risk"],
            prediction["predicted_stress_index"],
            prediction["irrigation_priority_score"],
            prediction["irrigation_priority_category"],
        ))
        report_id = cursor.lastrowid

        return {
            "status": "success",
            "message": "Field analyzed and report saved successfully",
            "field_id": field_id,
            "observation_id": observation_id,
            "report_id": report_id,
            **prediction,
        }


@app.get("/reports")
def get_recent_reports(
    limit: int = Query(default=20, ge=1, le=200),
    officer: Dict[str, Any] = Depends(get_current_officer),
):
    with db_cursor(dictionary=True) as (cursor, _):
        where_sql = ""
        params_list = []
        if officer["role"] == "village_officer":
            where_sql = "WHERE v.village_id = %s"
            params_list.append(officer["assigned_village_id"])
        elif officer["role"] == "mandal_officer":
            where_sql = "WHERE m.mandal_id = %s"
            params_list.append(officer["assigned_mandal_id"])
        params_list.append(limit)
        cursor.execute(f"""
            SELECT
                ar.report_id, ar.field_id, ar.observation_id,
                ar.predicted_stress_risk, ar.predicted_stress_index,
                ar.irrigation_priority_score, ar.irrigation_priority_category,
                ar.analyzed_at, fl.field_name, fl.crop_type,
                fl.soil_type, fl.growth_stage, f.farmer_id, f.farmer_name,
                d.district_name AS district, s.state_name AS state,
                fo.observation_date, fo.soil_moisture_m3_m3, fo.ndvi
            FROM analysis_reports ar
            JOIN fields fl ON ar.field_id = fl.field_id
            JOIN farmers f ON fl.farmer_id = f.farmer_id
            JOIN villages v ON f.village_id = v.village_id
            JOIN mandals m ON v.mandal_id = m.mandal_id
            JOIN districts d ON m.district_id = d.district_id
            JOIN states s ON d.state_id = s.state_id
            JOIN field_observations fo ON ar.observation_id = fo.observation_id
            {where_sql}
            ORDER BY ar.analyzed_at DESC, ar.report_id DESC
            LIMIT %s
        """, tuple(params_list))
        reports = cursor.fetchall()
        return {
            "status": "success",
            "total_reports": len(reports),
            "reports": reports,
        }


@app.get("/fields/{field_id}/reports")
def get_field_reports(field_id: int, officer: Dict[str, Any] = Depends(get_current_officer)):
    assert_field_authorized(officer, field_id)
    with db_cursor(dictionary=True) as (cursor, _):
        cursor.execute("""
            SELECT
                fl.field_id, fl.field_name, fl.area_acres, fl.crop_type,
                fl.soil_type, fl.irrigation_method, fl.growth_stage,
                f.farmer_name, d.district_name AS district, s.state_name AS state
            FROM fields fl
            JOIN farmers f ON fl.farmer_id = f.farmer_id
            JOIN villages v ON f.village_id = v.village_id
            JOIN mandals m ON v.mandal_id = m.mandal_id
            JOIN districts d ON m.district_id = d.district_id
            JOIN states s ON d.state_id = s.state_id
            WHERE fl.field_id = %s
        """, (field_id,))
        field = cursor.fetchone()
        if not field:
            raise HTTPException(status_code=404, detail="Field not found")

        cursor.execute("""
            SELECT
                ar.report_id, ar.observation_id,
                ar.predicted_stress_risk, ar.predicted_stress_index,
                ar.irrigation_priority_score, ar.irrigation_priority_category,
                ar.analyzed_at, fo.observation_date,
                fo.soil_moisture_m3_m3, fo.soil_temperature_c,
                fo.air_temperature_c, fo.relative_humidity_pct,
                fo.rainfall_mm_day, fo.et0_mm_day, fo.actual_et_mm_day,
                fo.ndvi, fo.soil_ph, fo.soil_organic_carbon_pct,
                fo.nitrogen_kg_ha, fo.phosphorus_kg_ha,
                fo.potassium_kg_ha, fo.electrical_conductivity_ds_m,
                fo.irrigated_in_last_7_days
            FROM analysis_reports ar
            JOIN field_observations fo ON ar.observation_id = fo.observation_id
            WHERE ar.field_id = %s
            ORDER BY ar.analyzed_at DESC, ar.report_id DESC
        """, (field_id,))
        reports = cursor.fetchall()
        return {
            "status": "success",
            "field": field,
            "total_reports": len(reports),
            "reports": reports,
        }
