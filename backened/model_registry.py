"""Controlled ML model retraining, evaluation, promotion, versioning, and rollback service."""

from datetime import datetime
import json
import os
import shutil
from typing import Any, Dict, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score,
    mean_absolute_error,
    mean_squared_error,
    precision_recall_fscore_support,
    r2_score,
)
from sklearn.model_selection import GroupKFold, GroupShuffleSplit, KFold, StratifiedShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

import ml_engine

ARCHIVE_DIR = os.path.join(ml_engine.BASE_DIR, "models_archive")
DEFAULT_CSV_PATH = os.path.join(ml_engine.BASE_DIR, "crop_stress_dataset_synthetic_demo.csv")


def _load_registry() -> Dict[str, Any]:
    if not os.path.exists(ml_engine.REGISTRY_PATH):
        ml_engine.reload_model_bundle()
    if os.path.exists(ml_engine.REGISTRY_PATH):
        with open(ml_engine.REGISTRY_PATH, encoding="utf-8") as fh:
            return json.load(fh)
    return {"active_version": ml_engine.active_model_version, "versions": []}


def _save_registry(reg: Dict[str, Any]) -> None:
    with open(ml_engine.REGISTRY_PATH, "w", encoding="utf-8") as fh:
        json.dump(reg, fh, indent=2)


def _next_version(current_ver: str) -> str:
    try:
        parts = [int(x) for x in current_ver.lstrip("v").split(".")]
        while len(parts) < 3:
            parts.append(0)
        return f"v{parts[0]}.{parts[1] + 1}.0"
    except Exception:
        return f"v{datetime.now().strftime('%Y%m%d.%H%M')}"


def get_model_status() -> Dict[str, Any]:
    reg = _load_registry()
    active_entry = next(
        (v for v in reg.get("versions", []) if v["version"] == reg.get("active_version")),
        None,
    )
    return {
        "status": "success" if ml_engine.model_loaded else "error",
        "model_loaded": ml_engine.model_loaded,
        "model_load_error": ml_engine.model_load_error,
        "active_version": ml_engine.active_model_version,
        "trained_at": ml_engine.active_trained_at,
        "feature_columns": ml_engine.feature_cols,
        "dataset_notice": ml_engine.bundle.get("dataset_notice"),
        "active_metadata": active_entry,
        "version_history": reg.get("versions", []),
    }


def retrain_and_evaluate(
    dataset_path: Optional[str] = None,
    min_f1: float = 0.75,
    min_r2: float = 0.65,
) -> Dict[str, Any]:
    """
    Validate a labelled CSV dataset, train candidate Random Forest pipelines without leakage,
    compare against the active model, promote only if validation criteria pass, and archive previous version.
    """
    csv_path = dataset_path or DEFAULT_CSV_PATH
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"Training dataset not found: {csv_path}")

    df = pd.read_csv(csv_path)
    df.columns = [str(c).strip() for c in df.columns]

    expected_features = ml_engine.feature_cols or [
        "state", "district", "crop_type", "soil_type", "irrigation_method", "growth_stage",
        "soil_moisture_m3_m3", "soil_temperature_c", "air_temperature_c", "relative_humidity_pct",
        "rainfall_mm_day", "et0_mm_day", "actual_et_mm_day", "ndvi", "soil_ph",
        "soil_organic_carbon_pct", "nitrogen_kg_ha", "phosphorus_kg_ha", "potassium_kg_ha",
        "electrical_conductivity_ds_m", "irrigated_in_last_7_days",
    ]
    required = set(expected_features) | {"stress_risk", "stress_index_0_1"}
    missing = sorted(required - set(df.columns))
    if missing:
        raise ValueError(f"Training dataset missing required columns: {', '.join(missing)}")
    if len(df) < 50:
        raise ValueError(f"Training dataset too small ({len(df)} rows); at least 50 labelled rows required.")

    X = df[expected_features].copy()
    yc = df["stress_risk"].astype(str).str.strip()
    yr = pd.to_numeric(df["stress_index_0_1"], errors="coerce")
    if yr.isna().any():
        raise ValueError("stress_index_0_1 contains non-numeric values.")

    cat_cols = X.select_dtypes(include=["object", "category", "bool", "string"]).columns.tolist()
    num_cols = [c for c in X.columns if c not in cat_cols]

    pre = ColumnTransformer([
        ("num", Pipeline([("imputer", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), num_cols),
        ("cat", Pipeline([("imputer", SimpleImputer(strategy="most_frequent")), ("onehot", OneHotEncoder(handle_unknown="ignore"))]), cat_cols),
    ])

    if "field_id" in df.columns and df["field_id"].nunique() >= 5:
        groups = df["field_id"]
        tr, te = next(GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42).split(X, yc, groups))
        gtr = groups.iloc[tr]
        cv = GroupKFold(n_splits=min(3, gtr.nunique()))
        fit_kw = {"groups": gtr}
    else:
        tr, te = next(StratifiedShuffleSplit(n_splits=1, test_size=0.2, random_state=42).split(X, yc))
        cv = KFold(n_splits=3, shuffle=True, random_state=42)
        fit_kw = {}

    Xtr, Xte = X.iloc[tr], X.iloc[te]
    yctr, ycte = yc.iloc[tr], yc.iloc[te]
    yrtr, yrte = yr.iloc[tr], yr.iloc[te]

    # Train candidate pipelines with tuned RF hyperparameters matching train_crop_stress.py
    cls_pipe = Pipeline([
        ("preprocess", pre),
        ("model", RandomForestClassifier(n_estimators=120, max_depth=None, min_samples_leaf=1, class_weight="balanced", random_state=42, n_jobs=1)),
    ])
    cls_pipe.fit(Xtr, yctr)
    pred_c = cls_pipe.predict(Xte)
    p, r, f1, _ = precision_recall_fscore_support(ycte, pred_c, average="weighted", zero_division=0)
    cand_cls_metrics = {
        "model": "Random Forest",
        "accuracy": round(float(accuracy_score(ycte, pred_c)), 4),
        "precision_weighted": round(float(p), 4),
        "recall_weighted": round(float(r), 4),
        "f1_weighted": round(float(f1), 4),
    }

    reg_pipe = Pipeline([
        ("preprocess", pre),
        ("model", RandomForestRegressor(n_estimators=120, max_depth=None, min_samples_leaf=1, random_state=42, n_jobs=1)),
    ])
    reg_pipe.fit(Xtr, yrtr)
    pred_r = reg_pipe.predict(Xte)
    mse = float(mean_squared_error(yrte, pred_r))
    cand_reg_metrics = {
        "model": "Random Forest Regressor",
        "MAE": round(float(mean_absolute_error(yrte, pred_r)), 4),
        "MSE": round(mse, 5),
        "RMSE": round(float(np.sqrt(mse)), 4),
        "R2": round(float(r2_score(yrte, pred_r)), 4),
    }

    reg = _load_registry()
    active_ver = reg.get("active_version", "v1.0.0")
    active_entry = next((v for v in reg.get("versions", []) if v["version"] == active_ver), None)

    active_f1 = 0.0
    active_r2 = 0.0
    if active_entry:
        rf_c = next((m for m in active_entry.get("classification_metrics", []) if m.get("model") == "Random Forest"), None)
        rf_r = next((m for m in active_entry.get("regression_metrics", []) if m.get("model") == "Random Forest Regressor"), None)
        if rf_c:
            active_f1 = float(rf_c.get("f1_weighted", 0.0))
        if rf_r:
            active_r2 = float(rf_r.get("R2", 0.0))

    meets_floor = cand_cls_metrics["f1_weighted"] >= min_f1 and cand_reg_metrics["R2"] >= min_r2
    no_regression = cand_cls_metrics["f1_weighted"] >= (active_f1 - 0.01) and cand_reg_metrics["R2"] >= (active_r2 - 0.02)
    promoted = bool(meets_floor and no_regression)

    if not promoted:
        return {
            "status": "rejected",
            "promoted": False,
            "active_version": active_ver,
            "reason": (
                f"Candidate did not satisfy promotion gate (F1={cand_cls_metrics['f1_weighted']} vs floor {min_f1} / active {active_f1:.4f}; "
                f"R2={cand_reg_metrics['R2']} vs floor {min_r2} / active {active_r2:.4f})."
            ),
            "candidate_classification": cand_cls_metrics,
            "candidate_regression": cand_reg_metrics,
        }

    # Archive previous model before promoting
    os.makedirs(ARCHIVE_DIR, exist_ok=True)
    archive_name = f"crop_stress_models_{active_ver}.joblib"
    archive_path = os.path.join(ARCHIVE_DIR, archive_name)
    if os.path.exists(ml_engine.MODEL_PATH) and not os.path.exists(archive_path):
        shutil.copy2(ml_engine.MODEL_PATH, archive_path)
    if active_entry and not active_entry.get("archive_file"):
        active_entry["archive_file"] = archive_name

    new_version = _next_version(active_ver)
    trained_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    dataset_name = os.path.basename(csv_path)
    new_archive_name = f"crop_stress_models_{new_version}.joblib"
    new_archive_path = os.path.join(ARCHIVE_DIR, new_archive_name)

    data_origins = df["data_origin"].unique().tolist() if "data_origin" in df.columns else ["UPLOADED_LABELLED_CSV"]
    notice = (
        "Synthetic demonstration data; not field-validated"
        if any("SYNTHETIC" in str(o).upper() for o in data_origins)
        else f"Trained on validated labelled dataset ({dataset_name})"
    )

    new_bundle = {
        "classification_pipeline": cls_pipe,
        "regression_pipeline": reg_pipe,
        "feature_columns": expected_features,
        "categorical_columns": cat_cols,
        "numerical_columns": num_cols,
        "classification_labels": sorted(yc.unique().tolist()),
        "classification_metrics": [cand_cls_metrics],
        "regression_metrics": [cand_reg_metrics],
        "classifier_best_params": {"n_estimators": 120, "max_depth": None, "min_samples_leaf": 1},
        "regressor_best_params": {"n_estimators": 120, "max_depth": None, "min_samples_leaf": 1},
        "priority_method": "Rule-based irrigation urgency score combined with ETc water-balance deficit",
        "dataset_notice": notice,
        "dataset_source": dataset_name,
        "dataset_rows": len(df),
        "model_version": new_version,
        "trained_at": trained_at,
        "random_state": 42,
    }
    joblib.dump(new_bundle, ml_engine.MODEL_PATH)
    joblib.dump(new_bundle, new_archive_path)

    reg.setdefault("versions", []).append({
        "version": new_version,
        "trained_at": trained_at,
        "dataset_source": dataset_name,
        "dataset_rows": len(df),
        "algorithm_classifier": "RandomForestClassifier",
        "algorithm_regressor": "RandomForestRegressor",
        "classification_metrics": [cand_cls_metrics],
        "regression_metrics": [cand_reg_metrics],
        "archive_file": new_archive_name,
        "previous_version": active_ver,
    })
    reg["active_version"] = new_version
    _save_registry(reg)
    ml_engine.reload_model_bundle()

    return {
        "status": "promoted",
        "promoted": True,
        "previous_version": active_ver,
        "active_version": new_version,
        "trained_at": trained_at,
        "dataset_source": dataset_name,
        "dataset_rows": len(df),
        "classification_metrics": cand_cls_metrics,
        "regression_metrics": cand_reg_metrics,
    }


def rollback_model(target_version: Optional[str] = None) -> Dict[str, Any]:
    """Rollback active model to the previous archived version (or a specified version)."""
    reg = _load_registry()
    versions = reg.get("versions", [])
    current_ver = reg.get("active_version")

    if target_version is None:
        curr_entry = next((v for v in versions if v["version"] == current_ver), None)
        target_version = curr_entry.get("previous_version") if curr_entry else None
        if not target_version and len(versions) >= 2:
            target_version = versions[-2]["version"]

    if not target_version:
        raise ValueError("No previous model version available to roll back to.")

    target_entry = next((v for v in versions if v["version"] == target_version), None)
    if not target_entry or not target_entry.get("archive_file"):
        raise FileNotFoundError(f"Archived model file for version {target_version} not found.")

    archive_path = os.path.join(ARCHIVE_DIR, target_entry["archive_file"])
    if not os.path.exists(archive_path):
        raise FileNotFoundError(f"Archive missing on disk: {archive_path}")

    shutil.copy2(archive_path, ml_engine.MODEL_PATH)
    reg["active_version"] = target_version
    _save_registry(reg)
    ml_engine.reload_model_bundle()

    return {
        "status": "rolled_back",
        "previous_active": current_ver,
        "active_version": target_version,
        "model_loaded": ml_engine.model_loaded,
    }
