"""CSV data ingestion and validation service for prediction observations and labelled training datasets."""

from datetime import date, datetime
from io import StringIO
import os
import re
from typing import Any, Dict, List, Optional

import pandas as pd

from database import get_connection
from ml_engine import BASE_DIR, feature_cols

DATASETS_DIR = os.path.join(BASE_DIR, "datasets")
VALID_STRESS_LABELS = {"Low", "Moderate", "High", "Very High"}

PREDICTION_REQUIRED_COLS = {
    "field_id",
    "observation_date",
    "soil_moisture_m3_m3",
    "air_temperature_c",
    "relative_humidity_pct",
    "rainfall_mm_day",
}


def ensure_ingestion_table() -> None:
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS data_ingestion_logs (
                log_id INT NOT NULL AUTO_INCREMENT,
                filename VARCHAR(255) NOT NULL,
                ingestion_mode VARCHAR(50) NOT NULL,
                total_rows INT NOT NULL DEFAULT 0,
                accepted_rows INT NOT NULL DEFAULT 0,
                rejected_rows INT NOT NULL DEFAULT 0,
                status VARCHAR(30) NOT NULL,
                notes TEXT NULL,
                uploaded_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (log_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)
        conn.commit()
    finally:
        cur.close()
        conn.close()


def _parse_field_id(raw_val: Any) -> Optional[int]:
    if pd.isna(raw_val):
        return None
    s = str(raw_val).strip()
    m = re.fullmatch(r"FLD-0*(\d+)", s, flags=re.IGNORECASE)
    if m:
        return int(m.group(1))
    try:
        val = int(float(s))
        return val if val > 0 else None
    except (TypeError, ValueError):
        return None


def _opt_num(row: Dict[str, Any], col: str, min_val: Optional[float] = None, max_val: Optional[float] = None) -> Optional[float]:
    raw = row.get(col)
    if col not in row or raw is None or bool(pd.isna(raw)) or str(raw).strip() == "":
        return None
    val = float(raw)
    if min_val is not None and val < min_val:
        raise ValueError(f"{col} ({val}) is below minimum {min_val}")
    if max_val is not None and val > max_val:
        raise ValueError(f"{col} ({val}) exceeds maximum {max_val}")
    return val


def ingest_prediction_csv(csv_bytes: bytes, filename: str) -> Dict[str, Any]:
    """Validate and ingest new unlabelled observation records into field_observations."""
    ensure_ingestion_table()
    try:
        text = csv_bytes.decode("utf-8-sig")
        df = pd.read_csv(StringIO(text))
    except Exception as exc:
        raise ValueError(f"Unable to parse CSV file: {exc}")

    if df.empty:
        raise ValueError("Uploaded CSV contains no data rows.")

    df.columns = [str(c).strip() for c in df.columns]
    missing_cols = sorted(PREDICTION_REQUIRED_COLS - set(df.columns))
    if missing_cols:
        raise ValueError(f"CSV is missing required columns: {', '.join(missing_cols)}")

    conn = get_connection()
    cur: Any = conn.cursor(dictionary=True)
    accepted = 0
    rejected_details: List[Dict[str, Any]] = []
    seen_keys = set()

    try:
        cur.execute("SELECT field_id, farmer_id, crop_type FROM fields")
        fields_map = {r["field_id"]: r for r in cur.fetchall()}

        cur.execute("SELECT field_id, observation_date FROM field_observations")
        existing_obs = {(r["field_id"], str(r["observation_date"])) for r in cur.fetchall()}

        for row_num, row in enumerate(df.to_dict("records"), start=2):  # 1-based + header
            try:
                fid = _parse_field_id(row["field_id"])
                if fid is None or fid not in fields_map:
                    raise ValueError(f"Invalid or unknown field_id: {row['field_id']!r}")

                db_field = fields_map[fid]
                if "farmer_id" in df.columns and not pd.isna(row["farmer_id"]):
                    raw_farmer = str(row["farmer_id"]).strip()
                    m_f = re.fullmatch(r"FRM-0*(\d+)", raw_farmer, flags=re.IGNORECASE)
                    parsed_farmer = int(m_f.group(1)) if m_f else int(float(raw_farmer))
                    if parsed_farmer != db_field["farmer_id"]:
                        raise ValueError(f"farmer_id {parsed_farmer} does not match field {fid} owner ({db_field['farmer_id']})")

                if "crop_type" in df.columns and not pd.isna(row["crop_type"]):
                    csv_crop = str(row["crop_type"]).strip()
                    if csv_crop and csv_crop.lower() != db_field["crop_type"].lower():
                        raise ValueError(f"crop_type '{csv_crop}' does not match field {fid} crop '{db_field['crop_type']}'")

                obs_dt = date.fromisoformat(str(row["observation_date"]).strip()[:10])
                obs_key = (fid, str(obs_dt))
                if obs_key in existing_obs or obs_key in seen_keys:
                    raise ValueError(f"Duplicate observation for field_id={fid} on {obs_dt}")

                sm = _opt_num(row, "soil_moisture_m3_m3", 0.0, 1.0)
                air_t = _opt_num(row, "air_temperature_c", -20.0, 70.0)
                hum = _opt_num(row, "relative_humidity_pct", 0.0, 100.0)
                rain = _opt_num(row, "rainfall_mm_day", 0.0, None)
                if sm is None or air_t is None or hum is None or rain is None:
                    raise ValueError("Missing required numeric observation value (soil_moisture, air_temperature, humidity, or rainfall)")

                soil_t = _opt_num(row, "soil_temperature_c", -20.0, 70.0)
                et0 = _opt_num(row, "et0_mm_day", 0.0, None)
                act_et = _opt_num(row, "actual_et_mm_day", 0.0, None)
                ndvi = _opt_num(row, "ndvi", -1.0, 1.0)
                ph = _opt_num(row, "soil_ph", 0.0, 14.0)
                oc = _opt_num(row, "soil_organic_carbon_pct", 0.0, 100.0)
                n_ha = _opt_num(row, "nitrogen_kg_ha", 0.0, None)
                p_ha = _opt_num(row, "phosphorus_kg_ha", 0.0, None)
                k_ha = _opt_num(row, "potassium_kg_ha", 0.0, None)
                ec = _opt_num(row, "electrical_conductivity_ds_m", 0.0, None)

                irr_raw = row["irrigated_in_last_7_days"] if "irrigated_in_last_7_days" in df.columns else 0
                if pd.isna(irr_raw):
                    irr_flag = 0
                elif isinstance(irr_raw, str):
                    irr_flag = 1 if irr_raw.strip().lower() in {"1", "true", "yes"} else 0
                else:
                    irr_flag = int(bool(int(float(irr_raw))))

                cur.execute("""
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
                    fid, obs_dt, sm,
                    soil_t if soil_t is not None else air_t,
                    air_t, hum, rain,
                    et0 if et0 is not None else 5.0,
                    act_et if act_et is not None else 3.5,
                    ndvi if ndvi is not None else 0.60,
                    ph if ph is not None else 7.0,
                    oc if oc is not None else 0.60,
                    n_ha if n_ha is not None else 200.0,
                    p_ha if p_ha is not None else 25.0,
                    k_ha if k_ha is not None else 220.0,
                    ec if ec is not None else 0.90,
                    irr_flag,
                ))
                seen_keys.add(obs_key)
                accepted += 1
            except Exception as row_exc:
                rejected_details.append({"row": row_num, "reason": str(row_exc)})

        status = "completed" if accepted > 0 and not rejected_details else ("partial" if accepted > 0 else "rejected")
        cur.execute("""
            INSERT INTO data_ingestion_logs (
                filename, ingestion_mode, total_rows, accepted_rows, rejected_rows, status, notes
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (
            filename,
            "prediction_observations",
            len(df),
            accepted,
            len(rejected_details),
            status,
            f"Rejected sample: {rejected_details[:3]}" if rejected_details else "All observation rows validated and stored.",
        ))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()

    return {
        "status": "success" if accepted > 0 else "error",
        "ingestion_mode": "prediction_observations",
        "filename": filename,
        "total_rows": len(df),
        "accepted_rows": accepted,
        "rejected_rows": len(rejected_details),
        "rejected_details": rejected_details[:20],
        "uploaded_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "note": "Observations stored for dynamic ML prediction; model was NOT retrained (unlabelled input data).",
    }


def ingest_training_csv(csv_bytes: bytes, filename: str) -> Dict[str, Any]:
    """Validate labelled agricultural training CSV and store a structured snapshot for controlled retraining."""
    ensure_ingestion_table()
    try:
        text = csv_bytes.decode("utf-8-sig")
        df = pd.read_csv(StringIO(text))
    except Exception as exc:
        raise ValueError(f"Unable to parse CSV file: {exc}")

    if df.empty:
        raise ValueError("Training CSV contains no rows.")

    df.columns = [str(c).strip() for c in df.columns]
    required = set(feature_cols) | {"stress_risk", "stress_index_0_1"}
    missing = sorted(required - set(df.columns))
    if missing:
        raise ValueError(f"Labelled training CSV missing required columns: {', '.join(missing)}")

    # Validate targets
    bad_risk = set(df["stress_risk"].dropna().astype(str).str.strip()) - VALID_STRESS_LABELS
    if bad_risk:
        raise ValueError(f"Invalid stress_risk labels found: {sorted(bad_risk)}. Expected subset of {sorted(VALID_STRESS_LABELS)}")

    if bool(df["stress_risk"].isna().any()) or bool(df["stress_index_0_1"].isna().any()):
        raise ValueError("Labelled training CSV contains missing stress_risk or stress_index_0_1 target values.")

    stress_vals = pd.Series(pd.to_numeric(df["stress_index_0_1"], errors="coerce"))
    if bool(stress_vals.isna().any()) or bool((stress_vals < 0).any()) or bool((stress_vals > 1).any()):
        raise ValueError("stress_index_0_1 must contain numeric values strictly between 0 and 1.")

    os.makedirs(DATASETS_DIR, exist_ok=True)
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", filename)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    saved_path = os.path.join(DATASETS_DIR, f"{stamp}_{safe_name}")
    df.to_csv(saved_path, index=False)

    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
            INSERT INTO data_ingestion_logs (
                filename, ingestion_mode, total_rows, accepted_rows, rejected_rows, status, notes
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (
            filename,
            "labelled_training",
            len(df),
            len(df),
            0,
            "validated",
            f"Saved labelled dataset snapshot to {os.path.basename(saved_path)}",
        ))
        conn.commit()
    finally:
        cur.close()
        conn.close()

    return {
        "status": "success",
        "ingestion_mode": "labelled_training",
        "filename": filename,
        "dataset_path": saved_path,
        "total_rows": len(df),
        "label_distribution": df["stress_risk"].value_counts().to_dict(),
        "uploaded_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "note": "Dataset validated and stored. Run POST /api/model/retrain to train & evaluate a candidate model.",
    }


def get_ingestion_logs(limit: int = 30) -> List[Dict[str, Any]]:
    ensure_ingestion_table()
    conn = get_connection()
    cur: Any = conn.cursor(dictionary=True)
    try:
        cur.execute(
            "SELECT * FROM data_ingestion_logs ORDER BY uploaded_at DESC, log_id DESC LIMIT %s",
            (limit,),
        )
        rows = cur.fetchall()
        for r in rows:
            if r.get("uploaded_at"):
                r["uploaded_at"] = str(r["uploaded_at"])
        return rows
    finally:
        cur.close()
        conn.close()
