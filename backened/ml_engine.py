"""Shared ML model loader, version management, prediction, and ETc water balance calculations."""

from datetime import date, datetime
import json
import math
import os
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
import pandas as pd
from fastapi import HTTPException

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "crop_stress_models.joblib")
REGISTRY_PATH = os.path.join(BASE_DIR, "model_registry.json")

FEATURE_LABELS: Dict[str, str] = {
    "state": "State",
    "district": "District",
    "crop_type": "Crop Type",
    "soil_type": "Soil Type",
    "irrigation_method": "Irrigation Method",
    "growth_stage": "Growth Stage",
    "soil_moisture_m3_m3": "Soil Moisture (m³/m³)",
    "soil_temperature_c": "Soil Temperature (°C)",
    "air_temperature_c": "Air Temperature (°C)",
    "relative_humidity_pct": "Relative Humidity (%)",
    "rainfall_mm_day": "Rainfall (mm/day)",
    "et0_mm_day": "Reference ET0 (mm/day)",
    "actual_et_mm_day": "Actual ET (mm/day)",
    "ndvi": "Vegetation Index (NDVI)",
    "soil_ph": "Soil pH",
    "soil_organic_carbon_pct": "Soil Organic Carbon (%)",
    "nitrogen_kg_ha": "Nitrogen (kg/ha)",
    "phosphorus_kg_ha": "Phosphorus (kg/ha)",
    "potassium_kg_ha": "Potassium (kg/ha)",
    "electrical_conductivity_ds_m": "Electrical Conductivity (dS/m)",
    "irrigated_in_last_7_days": "Irrigated in Last 7 Days",
}

ACRE_TO_M2 = 4046.85642
TARGET_SOIL_MOISTURE = 0.27
ROOT_ZONE_DEPTH_MM = 300.0

# FAO-56 inspired soil hydraulic properties (Field Capacity, Wilting Point, Effective Root Depth)
SOIL_HYDRAULIC_PROFILES: Dict[str, Dict[str, float]] = {
    "Black": {"field_capacity": 0.34, "wilting_point": 0.16, "root_depth_mm": 350.0},
    "Alluvial": {"field_capacity": 0.31, "wilting_point": 0.14, "root_depth_mm": 300.0},
    "Loamy": {"field_capacity": 0.27, "wilting_point": 0.12, "root_depth_mm": 300.0},
    "Red": {"field_capacity": 0.24, "wilting_point": 0.10, "root_depth_mm": 280.0},
    "Sandy": {"field_capacity": 0.18, "wilting_point": 0.06, "root_depth_mm": 250.0},
}

# FAO-56 readily available water depletion fraction (p) by crop
CROP_DEPLETION_FRACTION: Dict[str, float] = {
    "Paddy": 0.20,
    "Chilli": 0.35,
    "Groundnut": 0.50,
    "Maize": 0.55,
    "Cotton": 0.65,
}

# Growth stage sensitivity weights for irrigation urgency
STAGE_SENSITIVITY: Dict[str, float] = {
    "Flowering": 1.00,
    "Fruiting": 0.90,
    "Vegetative": 0.60,
    "Maturity": 0.25,
}

# FAO-56 inspired crop coefficients (Kc) by crop and growth stage
CROP_STAGE_KC: Dict[str, Dict[str, float]] = {
    "Paddy": {"Vegetative": 1.05, "Flowering": 1.20, "Fruiting": 1.15, "Maturity": 0.90},
    "Cotton": {"Vegetative": 0.75, "Flowering": 1.15, "Fruiting": 1.10, "Maturity": 0.70},
    "Maize": {"Vegetative": 0.80, "Flowering": 1.20, "Fruiting": 1.05, "Maturity": 0.65},
    "Chilli": {"Vegetative": 0.75, "Flowering": 1.05, "Fruiting": 1.05, "Maturity": 0.85},
    "Groundnut": {"Vegetative": 0.70, "Flowering": 1.05, "Fruiting": 1.00, "Maturity": 0.65},
}

# Standard application efficiency by irrigation method
IRRIGATION_EFFICIENCY: Dict[str, float] = {
    "Drip": 0.90,
    "Sprinkler": 0.75,
    "Borewell": 0.65,
    "Canal": 0.60,
    "Rainfed": 0.65,
}

# Module-level state populated by reload_model_bundle()
bundle: Dict[str, Any] = {}
classifier: Any = None
regressor: Any = None
feature_cols: List[str] = []
cat_cols: List[str] = []
num_cols: List[str] = []
model_loaded: bool = False
model_load_error: Optional[str] = None
active_model_version: str = "v1.0.0"
active_trained_at: Optional[str] = None


def _ensure_initial_registry(loaded_bundle: Dict[str, Any]) -> None:
    if os.path.exists(REGISTRY_PATH):
        return
    mtime = datetime.fromtimestamp(os.path.getmtime(MODEL_PATH)).strftime("%Y-%m-%d %H:%M:%S")
    initial_entry = {
        "version": "v1.0.0",
        "trained_at": loaded_bundle.get("trained_at", mtime),
        "dataset_source": loaded_bundle.get("dataset_source", "crop_stress_dataset_synthetic_demo.csv"),
        "dataset_rows": loaded_bundle.get("dataset_rows", 5000),
        "algorithm_classifier": "RandomForestClassifier",
        "algorithm_regressor": "RandomForestRegressor",
        "classification_metrics": loaded_bundle.get("classification_metrics", []),
        "regression_metrics": loaded_bundle.get("regression_metrics", []),
        "classifier_best_params": loaded_bundle.get("classifier_best_params", {}),
        "regressor_best_params": loaded_bundle.get("regressor_best_params", {}),
        "archive_file": None,
    }
    with open(REGISTRY_PATH, "w", encoding="utf-8") as fh:
        json.dump(
            {"active_version": "v1.0.0", "versions": [initial_entry]},
            fh,
            indent=2,
        )


def reload_model_bundle(model_path: str = MODEL_PATH) -> bool:
    """Load or reload the serialized preprocessing + ML pipelines safely."""
    global bundle, classifier, regressor, feature_cols, cat_cols, num_cols
    global model_loaded, model_load_error, active_model_version, active_trained_at

    try:
        if not os.path.exists(model_path):
            raise FileNotFoundError(f"Model file not found: {model_path}")

        loaded = joblib.load(model_path)
        cls_pipe = loaded["classification_pipeline"]
        reg_pipe = loaded["regression_pipeline"]

        if hasattr(cls_pipe.named_steps.get("model"), "n_jobs"):
            cls_pipe.named_steps["model"].n_jobs = 1
        if hasattr(reg_pipe.named_steps.get("model"), "n_jobs"):
            reg_pipe.named_steps["model"].n_jobs = 1

        _ensure_initial_registry(loaded)
        reg_meta = {}
        if os.path.exists(REGISTRY_PATH):
            with open(REGISTRY_PATH, encoding="utf-8") as fh:
                reg_meta = json.load(fh)

        bundle = loaded
        classifier = cls_pipe
        regressor = reg_pipe
        feature_cols = list(loaded["feature_columns"])
        cat_cols = list(loaded.get("categorical_columns", []))
        num_cols = list(loaded.get("numerical_columns", [c for c in feature_cols if c not in cat_cols]))
        active_model_version = loaded.get("model_version") or reg_meta.get("active_version") or "v1.0.0"
        active_trained_at = loaded.get("trained_at") or (
            reg_meta.get("versions", [{}])[-1].get("trained_at") if reg_meta.get("versions") else None
        )
        model_loaded = True
        model_load_error = None
        return True
    except Exception as exc:
        bundle = {}
        classifier = None
        regressor = None
        model_loaded = False
        model_load_error = str(exc)
        return False


# Initial load at module import (graceful if missing/corrupted)
reload_model_bundle()


def get_crop_kc(crop_type: Optional[str], growth_stage: Optional[str]) -> float:
    return CROP_STAGE_KC.get(crop_type or "", {}).get(growth_stage or "", 1.0)


def get_soil_profile(soil_type: Optional[str]) -> Dict[str, float]:
    return SOIL_HYDRAULIC_PROFILES.get(
        soil_type or "",
        {"field_capacity": TARGET_SOIL_MOISTURE, "wilting_point": 0.12, "root_depth_mm": ROOT_ZONE_DEPTH_MM},
    )


def calculate_vpd_kpa(air_temp_c: Optional[float], rel_humidity_pct: Optional[float]) -> float:
    """Calculate atmospheric Vapor Pressure Deficit (kPa) from temperature and relative humidity."""
    if air_temp_c is None or rel_humidity_pct is None:
        return 0.0
    t = float(air_temp_c)
    rh = max(0.0, min(100.0, float(rel_humidity_pct)))
    es = 0.6108 * math.exp((17.27 * t) / (t + 237.3))
    ea = es * (rh / 100.0)
    return round(max(0.0, es - ea), 2)


def compute_fao56_water_balance(
    soil_moisture_m3_m3: float,
    soil_type: Optional[str],
    crop_type: Optional[str],
    growth_stage: Optional[str],
    et0_mm_day: float,
    actual_et_mm_day: float,
    air_temp_c: Optional[float] = None,
    rel_humidity_pct: Optional[float] = None,
) -> Dict[str, float]:
    """Compute FAO-56 root-zone TAW, RAW, depletion, water stress coefficient (Ks), and VPD."""
    profile = get_soil_profile(soil_type)
    fc = profile["field_capacity"]
    wp = profile["wilting_point"]
    rd = profile["root_depth_mm"]
    p = CROP_DEPLETION_FRACTION.get(crop_type or "", 0.50)

    taw_mm = max(1.0, (fc - wp) * rd)
    raw_mm = p * taw_mm
    depletion_mm = max(0.0, (fc - float(soil_moisture_m3_m3)) * rd)
    if depletion_mm <= raw_mm:
        ks = 1.0
    else:
        ks = max(0.0, min(1.0, (taw_mm - depletion_mm) / max(taw_mm - raw_mm, 1e-6)))

    kc = get_crop_kc(crop_type, growth_stage)
    etc_mm_day = max(0.0, float(et0_mm_day) * kc)
    cwsi_et = max(0.0, min(1.0, 1.0 - (float(actual_et_mm_day) / etc_mm_day))) if etc_mm_day > 0 else 0.0
    vpd_kpa = calculate_vpd_kpa(air_temp_c, rel_humidity_pct)

    return {
        "field_capacity": round(fc, 3),
        "wilting_point": round(wp, 3),
        "root_depth_mm": round(rd, 1),
        "taw_mm": round(taw_mm, 1),
        "raw_mm": round(raw_mm, 1),
        "depletion_mm": round(depletion_mm, 1),
        "ks_coefficient": round(ks, 3),
        "cwsi_et_deficit": round(cwsi_et, 3),
        "vpd_kpa": vpd_kpa,
    }


def get_irrigation_efficiency(irrigation_method: Optional[str]) -> float:
    return IRRIGATION_EFFICIENCY.get(irrigation_method or "", 0.70)


def map_stress_display(raw_label: str) -> str:
    """Map ML stress label to officer-friendly Low / Medium / High label."""
    if raw_label == "Moderate":
        return "Medium"
    if raw_label == "Very High":
        return "High"
    return raw_label or "Unavailable"


def map_priority_tier(priority_category: str) -> str:
    """Map rule-based priority category to High / Medium / Low Priority tiers."""
    if priority_category in {"Critical Priority", "High Priority"}:
        return "High Priority"
    if priority_category == "Moderate Priority":
        return "Medium Priority"
    return "Low Priority"


def _num_array(df: pd.DataFrame, col: str, default: float) -> np.ndarray:
    """Convert a DataFrame column to a float NumPy array, filling missing values with default."""
    return pd.Series(pd.to_numeric(df[col], errors="coerce"), index=df.index).fillna(default).to_numpy()


def calculate_irrigation_priority(data: pd.DataFrame, stress_index: np.ndarray):
    """Compute rule-based irrigation priority score (0-100) and category."""
    sm_vals = _num_array(data, "soil_moisture_m3_m3", TARGET_SOIL_MOISTURE)
    rain_vals = _num_array(data, "rainfall_mm_day", 0.0)

    moisture_deficit = np.clip((TARGET_SOIL_MOISTURE - sm_vals) / 0.22, 0, 1)
    rainfall_relief = np.clip(rain_vals / 18.0, 0, 1)
    score = np.clip(
        100
        * (
            0.72 * np.clip(stress_index, 0, 1)
            + 0.20 * moisture_deficit
            + 0.08 * (1 - rainfall_relief)
        ),
        0,
        100,
    )
    category = pd.cut(
        score,
        bins=[-0.001, 25, 50, 75, 100.001],
        labels=["Low Priority", "Moderate Priority", "High Priority", "Critical Priority"],
    )
    return float(score[0]), str(category[0])


def assess_data_quality(
    observation_date: Optional[str],
    soil_type: Optional[str],
    crop_type: Optional[str],
    growth_stage: Optional[str],
    soil_moisture_m3_m3: Optional[float],
    et0_mm_day: Optional[float],
    actual_et_mm_day: Optional[float],
) -> Dict[str, Any]:
    """Evaluate sensor freshness, missing/provisional parameters, and recommendation confidence."""
    notes: List[str] = []
    stale = False
    days_old: Optional[int] = None

    if observation_date:
        try:
            obs_d = date.fromisoformat(str(observation_date)[:10])
            days_old = (date.today() - obs_d).days
            if days_old > 14:
                stale = True
                notes.append(f"Observation is {days_old} days old; re-check field moisture before irrigating.")
        except ValueError:
            notes.append("Observation date format is unrecognized.")
    else:
        notes.append("Observation date is missing.")

    if not soil_type or soil_type not in SOIL_HYDRAULIC_PROFILES:
        notes.append("Soil hydraulic properties estimated using default Loamy profile (not lab-measured).")
    else:
        notes.append(f"Field capacity and root depth are provisional FAO-56 estimates for {soil_type} soil.")

    if not crop_type or crop_type not in CROP_STAGE_KC:
        notes.append("Crop coefficient (Kc) uses generic fallback 1.00.")
    if not growth_stage:
        notes.append("Growth stage missing; stage sensitivity assumed.")

    missing_core = sum(v is None for v in (soil_moisture_m3_m3, et0_mm_day, actual_et_mm_day))
    if missing_core > 0:
        confidence = "Low"
    elif stale or not soil_type or not crop_type:
        confidence = "Medium"
    else:
        confidence = "High"

    return {
        "confidence_level": confidence,
        "stale_observation": stale,
        "days_since_observation": days_old,
        "soil_profile_provisional": True,
        "ml_training_origin": "Synthetic demonstration dataset (5,000 rows)",
        "assumptions": notes,
    }


def calculate_water_requirement(
    area_acres: Optional[float],
    soil_moisture_m3_m3: Optional[float],
    et0_mm_day: Optional[float],
    actual_et_mm_day: Optional[float],
    rainfall_mm_day: Optional[float],
    priority_category: str,
    crop_type: Optional[str] = None,
    growth_stage: Optional[str] = None,
    irrigation_method: Optional[str] = None,
    soil_type: Optional[str] = None,
    forecast_rain_mm: float = 0.0,
) -> Dict[str, Any]:
    """
    Calculate net and gross irrigation water requirement (m³ and litres) from actual inputs.

    Uses FAO-56 crop evapotranspiration ETc = ET0 * Kc(crop, stage), soil-specific field capacity
    and root-zone depth, 70% effective rainfall, and method application efficiency.
    """
    if (
        area_acres is None
        or soil_moisture_m3_m3 is None
        or et0_mm_day is None
        or actual_et_mm_day is None
        or rainfall_mm_day is None
        or not all(math.isfinite(float(v)) for v in (area_acres, soil_moisture_m3_m3, et0_mm_day, actual_et_mm_day, rainfall_mm_day))
        or area_acres <= 0
    ):
        return {
            "calculable": False,
            "water_m3": None,
            "water_litres": None,
            "gross_water_m3": None,
            "gross_water_litres": None,
            "net_depth_mm": None,
            "gross_depth_mm": None,
            "area_m2": None,
            "reason": "Recommended water quantity cannot be calculated because field area or moisture/ET0/rainfall data is unavailable.",
        }

    kc = get_crop_kc(crop_type, growth_stage)
    efficiency = get_irrigation_efficiency(irrigation_method)
    soil_profile = get_soil_profile(soil_type)
    target_fc = soil_profile["field_capacity"]
    wp = soil_profile["wilting_point"]
    root_depth_mm = soil_profile["root_depth_mm"]
    p_frac = CROP_DEPLETION_FRACTION.get(crop_type or "", 0.50)
    taw_mm = max(1.0, (target_fc - wp) * root_depth_mm)
    raw_mm = p_frac * taw_mm
    area_m2 = float(area_acres) * ACRE_TO_M2

    etc_mm_day = float(et0_mm_day) * kc
    soil_deficit_mm = max(0.0, (target_fc - float(soil_moisture_m3_m3)) * root_depth_mm)
    et_deficit_mm = max(0.0, etc_mm_day - float(actual_et_mm_day))
    effective_rain_mm = 0.70 * max(0.0, float(rainfall_mm_day))
    effective_forecast_mm = 0.70 * max(0.0, float(forecast_rain_mm or 0.0))

    # FAO-56 refill logic:
    # 1) If soil moisture is still within Readily Available Water (depletion <= RAW) and ET deficit <= 1 mm/day
    #    on a Low Priority field, no irrigation is required yet.
    # 2) During Maturity, taper irrigation: only irrigate if depletion exceeds RAW and there is active ET deficit.
    if soil_deficit_mm <= raw_mm and et_deficit_mm <= 1.0 and priority_category == "Low Priority":
        base_net_depth_mm = 0.0
    elif growth_stage == "Maturity" and priority_category in {"Low Priority", "Moderate Priority"} and et_deficit_mm <= 0.5:
        base_net_depth_mm = 0.0
    else:
        # Cap single-application net depth at 65 mm to avoid unrealistic single-event flood recommendations
        raw_need_mm = max(0.0, soil_deficit_mm + et_deficit_mm - effective_rain_mm)
        base_net_depth_mm = min(65.0, raw_need_mm)

    net_depth_mm = max(0.0, base_net_depth_mm - effective_forecast_mm)
    if priority_category == "Low Priority" and float(soil_moisture_m3_m3) >= target_fc:
        net_depth_mm = 0.0

    gross_depth_mm = net_depth_mm / efficiency if efficiency > 0 else net_depth_mm
    net_water_m3 = round((net_depth_mm / 1000.0) * area_m2, 1)
    net_water_litres = int(round(net_water_m3 * 1000.0))
    gross_water_m3 = round((gross_depth_mm / 1000.0) * area_m2, 1)
    gross_water_litres = int(round(gross_water_m3 * 1000.0))
    base_water_m3 = round((base_net_depth_mm / 1000.0) * area_m2, 1)
    rain_saved_m3 = round(max(0.0, base_water_m3 - net_water_m3), 1)

    return {
        "calculable": True,
        "water_m3": net_water_m3,
        "water_litres": net_water_litres,
        "gross_water_m3": gross_water_m3,
        "gross_water_litres": gross_water_litres,
        "net_depth_mm": round(net_depth_mm, 1),
        "gross_depth_mm": round(gross_depth_mm, 1),
        "area_m2": round(area_m2, 1),
        "kc": round(kc, 2),
        "etc_mm_day": round(etc_mm_day, 2),
        "irrigation_efficiency": round(efficiency, 2),
        "soil_deficit_mm": round(soil_deficit_mm, 1),
        "et_deficit_mm": round(et_deficit_mm, 1),
        "effective_rain_mm": round(effective_rain_mm, 1),
        "effective_forecast_rain_mm": round(effective_forecast_mm, 1),
        "rain_adjusted": rain_saved_m3 > 0,
        "rain_saved_m3": rain_saved_m3,
        "calculation_basis": (
            f"ETc = ET0 x Kc ({kc:.2f}) = {etc_mm_day:.2f} mm/day; net irrigation combines soil moisture deficit "
            f"(vs 0.27 m³/m³ over 0.30 m root zone) + ET deficit minus 70% effective rainfall; "
            f"gross accounts for {int(efficiency * 100)}% {irrigation_method or 'field'} efficiency."
        ),
    }


def _normalize_bool_flag(value: Any) -> Any:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return np.nan
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return int(bool(value))
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "1", "yes"}:
            return 1
        if lowered in {"false", "0", "no"}:
            return 0
    raise ValueError(f"Invalid boolean value for irrigated_in_last_7_days: {value!r}")


def _prepare_feature_row(features: Dict[str, Any]) -> Dict[str, Any]:
    missing = [col for col in feature_cols if col not in features]
    if missing:
        raise HTTPException(status_code=422, detail={"missing_features": missing})

    row: Dict[str, Any] = {}
    for col in feature_cols:
        val = features[col]
        if col == "irrigated_in_last_7_days":
            try:
                row[col] = _normalize_bool_flag(val)
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc))
        elif col in cat_cols:
            if val is None or str(val).strip() == "":
                row[col] = np.nan
            else:
                row[col] = str(val).strip()
        else:
            if val is None or (isinstance(val, str) and val.strip() == ""):
                row[col] = np.nan
            else:
                try:
                    num_val = float(val)
                    if not np.isfinite(num_val):
                        raise ValueError("non-finite")
                    row[col] = num_val
                except (TypeError, ValueError):
                    raise HTTPException(
                        status_code=422,
                        detail=f"Feature '{col}' must be a valid finite number, got {val!r}",
                    )
    return row


def run_batch_stress_predictions(features_list: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Run vectorized ML classification, regression, and irrigation priority for a batch of feature dicts."""
    if not features_list:
        return []
    if not model_loaded or classifier is None or regressor is None:
        raise HTTPException(
            status_code=503,
            detail=f"ML model unavailable: {model_load_error or 'not loaded'}",
        )

    rows = [_prepare_feature_row(f) for f in features_list]
    input_df = pd.DataFrame(rows)

    pred_risks = classifier.predict(input_df)
    pred_stresses = np.clip(regressor.predict(input_df), 0, 1)
    pred_probs = classifier.predict_proba(input_df) if hasattr(classifier, "predict_proba") else None
    classes = list(classifier.classes_) if pred_probs is not None else []

    sm_vals = _num_array(input_df, "soil_moisture_m3_m3", TARGET_SOIL_MOISTURE)
    rain_vals = _num_array(input_df, "rainfall_mm_day", 0.0)
    et0_vals = _num_array(input_df, "et0_mm_day", 5.0)
    act_et_vals = _num_array(input_df, "actual_et_mm_day", 3.5)
    air_t_vals = _num_array(input_df, "air_temperature_c", 30.0)
    rh_vals = _num_array(input_df, "relative_humidity_pct", 60.0)

    water_balances: List[Dict[str, float]] = []
    depletion_ratios = np.zeros(len(rows))
    stage_weights = np.zeros(len(rows))
    vpd_stress = np.zeros(len(rows))

    for i, r in enumerate(rows):
        soil_t = r.get("soil_type") if isinstance(r.get("soil_type"), str) else None
        crop_t = r.get("crop_type") if isinstance(r.get("crop_type"), str) else None
        stage_t = r.get("growth_stage") if isinstance(r.get("growth_stage"), str) else None
        wb = compute_fao56_water_balance(
            soil_moisture_m3_m3=float(sm_vals[i]),
            soil_type=soil_t,
            crop_type=crop_t,
            growth_stage=stage_t,
            et0_mm_day=float(et0_vals[i]),
            actual_et_mm_day=float(act_et_vals[i]),
            air_temp_c=float(air_t_vals[i]),
            rel_humidity_pct=float(rh_vals[i]),
        )
        water_balances.append(wb)
        depletion_ratios[i] = min(1.0, wb["depletion_mm"] / max(wb["taw_mm"], 1.0))
        stage_weights[i] = STAGE_SENSITIVITY.get(stage_t or "", 0.60)
        vpd_stress[i] = min(1.0, max(0.0, (wb["vpd_kpa"] - 1.0) / 3.0))

    rainfall_relief = np.clip(rain_vals / 18.0, 0, 1)
    scores = np.clip(
        100
        * (
            0.58 * np.clip(pred_stresses, 0, 1)
            + 0.22 * depletion_ratios
            + 0.10 * stage_weights
            + 0.05 * vpd_stress
            + 0.05 * (1 - rainfall_relief)
        ),
        0,
        100,
    )
    categories = pd.cut(
        scores,
        bins=[-0.001, 25, 50, 75, 100.001],
        labels=["Low Priority", "Moderate Priority", "High Priority", "Critical Priority"],
    )

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    results: List[Dict[str, Any]] = []
    for i in range(len(rows)):
        risk_str = str(pred_risks[i])
        stress_val = float(pred_stresses[i])
        score_val = float(scores[i])
        cat_str = str(categories[i])
        probs_dict = (
            {str(cls): round(float(p), 3) for cls, p in zip(classes, pred_probs[i])}
            if pred_probs is not None
            else {}
        )
        results.append({
            "predicted_stress_risk": risk_str,
            "stress_display": map_stress_display(risk_str),
            "predicted_stress_index": round(stress_val, 3),
            "stress_probabilities": probs_dict,
            "irrigation_priority_score": round(score_val, 1),
            "irrigation_priority_category": cat_str,
            "priority_tier": map_priority_tier(cat_str),
            "water_balance": water_balances[i],
            "model_version": active_model_version,
            "predicted_at": now_str,
        })
    return results


def run_stress_prediction(features: Dict[str, Any]) -> Dict[str, Any]:
    """Validate feature dict and run trained ML pipelines + irrigation priority."""
    return run_batch_stress_predictions([features])[0]


def get_model_categories() -> Dict[str, List[str]]:
    """Extract known categorical values directly from the fitted OneHotEncoder."""
    if not model_loaded or classifier is None:
        return {}
    try:
        encoder = (
            classifier.named_steps["preprocess"]
            .named_transformers_["cat"]
            .named_steps["onehot"]
        )
        return {
            col: [str(v) for v in cats]
            for col, cats in zip(cat_cols, encoder.categories_)
        }
    except Exception:
        return {}


def get_contributing_factors(top_n: int = 10) -> List[Dict[str, Any]]:
    """Compute aggregated Random Forest feature importances mapped to original inputs."""
    if not model_loaded or classifier is None or regressor is None:
        return []
    pre = classifier.named_steps["preprocess"]
    rf_cls = classifier.named_steps["model"]
    rf_reg = regressor.named_steps["model"]

    names = list(pre.get_feature_names_out())
    cls_imp = getattr(rf_cls, "feature_importances_", np.zeros(len(names)))
    reg_imp = getattr(rf_reg, "feature_importances_", np.zeros(len(names)))
    combined = 0.5 * cls_imp + 0.5 * reg_imp

    grouped: Dict[str, float] = {c: 0.0 for c in feature_cols}
    for transformed_name, weight in zip(names, combined):
        matched = None
        for col in feature_cols:
            if transformed_name == f"num__{col}" or transformed_name.startswith(f"cat__{col}_"):
                matched = col
                break
        if matched is not None:
            grouped[matched] += float(weight)

    total = sum(grouped.values()) or 1.0
    ranked = sorted(grouped.items(), key=lambda kv: kv[1], reverse=True)[:top_n]
    return [
        {
            "feature": col,
            "label": FEATURE_LABELS.get(col, col),
            "importance_pct": round(100.0 * val / total, 1),
        }
        for col, val in ranked
    ]


def derive_recommended_action(
    priority_category: str,
    stress_risk: str,
    soil_moisture: float,
    rainfall_mm: float,
) -> str:
    """Determine practical irrigation and field inspection action in simple, clear English."""
    if priority_category == "Critical Priority":
        return "Water this crop right away and visit the field within 24 hours."
    if priority_category == "High Priority":
        if soil_moisture < 0.14:
            return "Water within 1 to 2 days — the soil is very dry."
        return "Give water within 2 days and check how the crop is doing."
    if priority_category == "Moderate Priority":
        if rainfall_mm >= 5.0:
            return "Watch soil moisture for 2 to 3 days; recent rain has helped a little."
        return "Plan to water in 3 to 4 days and keep checking the field."
    if stress_risk in {"High", "Very High"}:
        return "Visit the field to check for heat, nutrient shortage, or pests (not just dry soil)."
    return "No watering needed right now; keep checking regularly."
