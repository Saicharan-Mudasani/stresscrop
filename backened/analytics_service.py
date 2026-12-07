"""Database aggregation, analytics, charts, and data-driven insights for GramDrishti AI."""

from collections import defaultdict
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from database import ensure_decisions_table, get_connection, get_db_backend
from agronomy_service import (
    build_farmer_action_plan,
    build_simple_farmer_summary,
    compute_crop_urgency_score,
    compute_water_allocation,
    localize_farmer_analysis_te,
    recommend_irrigation_method,
)
from ml_engine import (
    assess_data_quality,
    bundle,
    calculate_water_requirement,
    derive_recommended_action,
    get_contributing_factors,
    map_stress_display,
    run_batch_stress_predictions,
    run_stress_prediction,
)
from weather_service import build_rainfall_irrigation_advisory, fetch_24h_rainfall_forecast


def _to_float(val: Any, default: float = 0.0) -> float:
    return float(val) if val is not None else default


def _is_high_stress(risk: str) -> bool:
    return risk in {"High", "Very High"}


def _stress_bucket(risk: str) -> str:
    if risk in {"High", "Very High"}:
        return "High"
    if risk == "Moderate":
        return "Moderate"
    return "Low"


def _field_diagnostic_notes(obs: Dict[str, Any]) -> List[str]:
    notes: List[str] = []
    sm = obs["soil_moisture_m3_m3"]
    air_t = obs["air_temperature_c"]
    et0 = obs["et0_mm_day"]
    act_et = obs["actual_et_mm_day"]
    ndvi = obs["ndvi"]
    rain = obs["rainfall_mm_day"]

    if sm < 0.14:
        notes.append(f"Soil is very dry ({sm * 100:.1f}% water — needs watering soon)")
    elif sm < 0.19:
        notes.append(f"Soil is getting dry ({sm * 100:.1f}% water)")
    if air_t >= 35.0:
        notes.append(f"Very hot weather ({air_t:.1f} °C)")
    if et0 > 0 and (act_et / et0) < 0.65:
        notes.append(f"Crop is not getting enough water (using {act_et:.1f} vs {et0:.1f} mm/day needed)")
    if ndvi < 0.55:
        notes.append(f"Plant leaves look weak/stressed (greenness {ndvi:.2f})")
    if rain < 2.0 and not obs["irrigated_in_last_7_days"]:
        notes.append("Very little rain and no watering in the last 7 days")
    return notes


def _build_prioritisation_reason(rec: Dict[str, Any]) -> str:
    notes = rec.get("diagnostic_notes") or []
    if notes:
        return "; ".join(notes[:2]) + f" (Risk score: {rec['predicted_stress_index']:.2f})."
    return (
        f"Soil water is {rec['soil_moisture_m3_m3'] * 100:.1f}%, "
        f"crop stress is {rec['stress_display']} ({rec['predicted_stress_index']:.2f})."
    )


def get_filter_options() -> Dict[str, Any]:
    """Return cascading administrative options, crops, and observation date bounds from MySQL."""
    conn = get_connection()
    cur: Any = conn.cursor(dictionary=True)
    try:
        cur.execute("""
            SELECT
                s.state_id, s.state_name,
                d.district_id, d.district_name,
                m.mandal_id, m.mandal_name,
                v.village_id, v.village_name
            FROM states s
            JOIN districts d ON s.state_id = d.state_id
            JOIN mandals m ON d.district_id = m.district_id
            JOIN villages v ON m.mandal_id = v.mandal_id
            ORDER BY s.state_name, d.district_name, m.mandal_name, v.village_name
        """)
        locations = cur.fetchall()

        cur.execute("SELECT DISTINCT crop_type FROM fields ORDER BY crop_type")
        crops = [r["crop_type"] for r in cur.fetchall()]

        cur.execute("""
            SELECT
                MIN(observation_date) AS min_date,
                MAX(observation_date) AS max_date
            FROM field_observations
        """)
        bounds = cur.fetchone() or {}

        mandals_map = {}
        villages = []
        for loc in locations:
            mid = loc["mandal_id"]
            if mid not in mandals_map:
                mandals_map[mid] = {
                    "mandal_id": mid,
                    "mandal_name": loc["mandal_name"],
                    "district_name": loc["district_name"],
                    "state_name": loc["state_name"],
                }
            villages.append({
                "village_id": loc["village_id"],
                "village_name": loc["village_name"],
                "mandal_id": mid,
                "mandal_name": loc["mandal_name"],
                "district_name": loc["district_name"],
                "state_name": loc["state_name"],
            })

        return {
            "status": "success",
            "mandals": sorted(mandals_map.values(), key=lambda x: x["mandal_name"]),
            "villages": villages,
            "crop_types": crops,
            "stress_categories": ["Low", "Moderate", "High"],
            "priority_categories": [
                "Critical Priority",
                "High Priority",
                "Moderate Priority",
                "Low Priority",
            ],
            "date_bounds": {
                "min_date": str(bounds["min_date"]) if bounds.get("min_date") else None,
                "max_date": str(bounds["max_date"]) if bounds.get("max_date") else None,
            },
        }
    finally:
        cur.close()
        conn.close()


def fetch_observations_with_predictions(
    mandal_id: Optional[int] = None,
    village_id: Optional[int] = None,
    crop_type: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
) -> Dict[str, Any]:
    """Fetch field & observation records, deduplicating saved reports and scoring unscored observations."""
    conn = get_connection()
    cur: Any = conn.cursor(dictionary=True)
    try:
        where_clauses = []
        params: List[Any] = []

        if mandal_id is not None:
            where_clauses.append("m.mandal_id = %s")
            params.append(mandal_id)
        if village_id is not None:
            where_clauses.append("v.village_id = %s")
            params.append(village_id)
        if crop_type and crop_type.lower() != "all":
            where_clauses.append("fl.crop_type = %s")
            params.append(crop_type)

        base_where = "WHERE " + " AND ".join(where_clauses) if where_clauses else ""

        cur.execute(f"""
            SELECT
                fl.field_id, fl.field_name, fl.area_acres, fl.crop_type,
                fl.soil_type, fl.irrigation_method, fl.growth_stage,
                f.farmer_id, f.farmer_name, f.phone,
                v.village_id, v.village_name,
                m.mandal_id, m.mandal_name,
                d.district_id, d.district_name AS district,
                s.state_id, s.state_name AS state
            FROM fields fl
            JOIN farmers f ON fl.farmer_id = f.farmer_id
            JOIN villages v ON f.village_id = v.village_id
            JOIN mandals m ON v.mandal_id = m.mandal_id
            JOIN districts d ON m.district_id = d.district_id
            JOIN states s ON d.state_id = s.state_id
            {base_where}
            ORDER BY fl.field_id
        """, tuple(params))
        fields = cur.fetchall()

        obs_where = list(where_clauses)
        obs_params = list(params)
        if date_from is not None:
            obs_where.append("fo.observation_date >= %s")
            obs_params.append(date_from)
        if date_to is not None:
            obs_where.append("fo.observation_date <= %s")
            obs_params.append(date_to)
        obs_where_sql = "WHERE " + " AND ".join(obs_where) if obs_where else ""

        cur.execute(f"""
            SELECT
                fo.observation_id, fo.field_id, fo.observation_date,
                fo.soil_moisture_m3_m3, fo.soil_temperature_c, fo.air_temperature_c,
                fo.relative_humidity_pct, fo.rainfall_mm_day, fo.et0_mm_day,
                fo.actual_et_mm_day, fo.ndvi, fo.soil_ph, fo.soil_organic_carbon_pct,
                fo.nitrogen_kg_ha, fo.phosphorus_kg_ha, fo.potassium_kg_ha,
                fo.electrical_conductivity_ds_m, fo.irrigated_in_last_7_days,
                fl.field_name, fl.area_acres, fl.crop_type, fl.soil_type,
                fl.irrigation_method, fl.growth_stage,
                f.farmer_id, f.farmer_name, f.phone,
                v.village_id, v.village_name,
                m.mandal_id, m.mandal_name,
                d.district_name AS district, s.state_name AS state,
                ar.report_id, ar.predicted_stress_risk, ar.predicted_stress_index,
                ar.irrigation_priority_score, ar.irrigation_priority_category, ar.analyzed_at
            FROM field_observations fo
            JOIN fields fl ON fo.field_id = fl.field_id
            JOIN farmers f ON fl.farmer_id = f.farmer_id
            JOIN villages v ON f.village_id = v.village_id
            JOIN mandals m ON v.mandal_id = m.mandal_id
            JOIN districts d ON m.district_id = d.district_id
            JOIN states s ON d.state_id = s.state_id
            LEFT JOIN (
                SELECT r1.*
                FROM analysis_reports r1
                INNER JOIN (
                    SELECT observation_id, MAX(report_id) AS max_rid
                    FROM analysis_reports
                    GROUP BY observation_id
                ) latest ON r1.report_id = latest.max_rid
            ) ar ON fo.observation_id = ar.observation_id
            {obs_where_sql}
            ORDER BY fo.observation_date ASC, fo.field_id ASC, fo.observation_id ASC
        """, tuple(obs_params))
        raw_obs = cur.fetchall()
    finally:
        cur.close()
        conn.close()

    enriched: List[Dict[str, Any]] = []
    feature_payloads: List[Dict[str, Any]] = []
    for r in raw_obs:
        rec = {
            "observation_id": r["observation_id"],
            "field_id": r["field_id"],
            "field_code": f"FLD-{r['field_id']:03d}",
            "field_name": r["field_name"],
            "area_acres": round(_to_float(r["area_acres"]), 2),
            "farmer_id": r["farmer_id"],
            "farmer_code": f"FRM-{r['farmer_id']:03d}",
            "farmer_name": r["farmer_name"],
            "phone": r["phone"],
            "village_id": r["village_id"],
            "village_name": r["village_name"],
            "mandal_id": r["mandal_id"],
            "mandal_name": r["mandal_name"],
            "district": r["district"],
            "state": r["state"],
            "crop_type": r["crop_type"],
            "soil_type": r["soil_type"],
            "irrigation_method": r["irrigation_method"],
            "growth_stage": r["growth_stage"],
            "observation_date": str(r["observation_date"]),
            "soil_moisture_m3_m3": round(_to_float(r["soil_moisture_m3_m3"]), 3),
            "soil_temperature_c": round(_to_float(r["soil_temperature_c"]), 2),
            "air_temperature_c": round(_to_float(r["air_temperature_c"]), 2),
            "relative_humidity_pct": round(_to_float(r["relative_humidity_pct"]), 2),
            "rainfall_mm_day": round(_to_float(r["rainfall_mm_day"]), 2),
            "et0_mm_day": round(_to_float(r["et0_mm_day"]), 2),
            "actual_et_mm_day": round(_to_float(r["actual_et_mm_day"]), 2),
            "ndvi": round(_to_float(r["ndvi"]), 3),
            "soil_ph": round(_to_float(r["soil_ph"]), 2),
            "soil_organic_carbon_pct": round(_to_float(r["soil_organic_carbon_pct"]), 2),
            "nitrogen_kg_ha": round(_to_float(r["nitrogen_kg_ha"]), 2),
            "phosphorus_kg_ha": round(_to_float(r["phosphorus_kg_ha"]), 2),
            "potassium_kg_ha": round(_to_float(r["potassium_kg_ha"]), 2),
            "electrical_conductivity_ds_m": round(_to_float(r["electrical_conductivity_ds_m"]), 2),
            "irrigated_in_last_7_days": bool(r["irrigated_in_last_7_days"]),
            "report_id": r.get("report_id"),
        }
        enriched.append(rec)
        feature_payloads.append({
            "state": rec["state"],
            "district": rec["district"],
            "crop_type": rec["crop_type"],
            "soil_type": rec["soil_type"],
            "irrigation_method": rec["irrigation_method"],
            "growth_stage": rec["growth_stage"],
            "soil_moisture_m3_m3": rec["soil_moisture_m3_m3"],
            "soil_temperature_c": rec["soil_temperature_c"],
            "air_temperature_c": rec["air_temperature_c"],
            "relative_humidity_pct": rec["relative_humidity_pct"],
            "rainfall_mm_day": rec["rainfall_mm_day"],
            "et0_mm_day": rec["et0_mm_day"],
            "actual_et_mm_day": rec["actual_et_mm_day"],
            "ndvi": rec["ndvi"],
            "soil_ph": rec["soil_ph"],
            "soil_organic_carbon_pct": rec["soil_organic_carbon_pct"],
            "nitrogen_kg_ha": rec["nitrogen_kg_ha"],
            "phosphorus_kg_ha": rec["phosphorus_kg_ha"],
            "potassium_kg_ha": rec["potassium_kg_ha"],
            "electrical_conductivity_ds_m": rec["electrical_conductivity_ds_m"],
            "irrigated_in_last_7_days": rec["irrigated_in_last_7_days"],
        })

    batch_preds = run_batch_stress_predictions(feature_payloads)
    for rec, pred in zip(enriched, batch_preds):
        rec.update(pred)
        rec["prediction_source"] = "live_ml_model_on_db_observation"
        rec["analyzed_at"] = pred["predicted_at"]

        rec["recommended_action"] = derive_recommended_action(
            rec["irrigation_priority_category"],
            rec["predicted_stress_risk"],
            rec["soil_moisture_m3_m3"],
            rec["rainfall_mm_day"],
        )
        rec["diagnostic_notes"] = _field_diagnostic_notes(rec)
        rec["prioritisation_reason"] = _build_prioritisation_reason(rec)
        rec["water_recommendation"] = calculate_water_requirement(
            area_acres=rec["area_acres"],
            soil_moisture_m3_m3=rec["soil_moisture_m3_m3"],
            et0_mm_day=rec["et0_mm_day"],
            actual_et_mm_day=rec["actual_et_mm_day"],
            rainfall_mm_day=rec["rainfall_mm_day"],
            priority_category=rec["irrigation_priority_category"],
            crop_type=rec["crop_type"],
            growth_stage=rec["growth_stage"],
            irrigation_method=rec["irrigation_method"],
            soil_type=rec["soil_type"],
        )

    return {"fields": fields, "observations": enriched}


def _generate_insights(
    latest_records: List[Dict[str, Any]],
    all_observations: List[Dict[str, Any]],
) -> List[str]:
    """Generate factual, data-backed analytical observations from filtered records."""
    if not latest_records:
        return ["No field observations match the selected filters."]

    insights: List[str] = []

    by_village: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"total": 0, "high": 0, "stress_sum": 0.0})
    for r in latest_records:
        v = r["village_name"]
        by_village[v]["total"] += 1
        by_village[v]["stress_sum"] += r["predicted_stress_index"]
        if _is_high_stress(r["predicted_stress_risk"]):
            by_village[v]["high"] += 1

    if len(by_village) >= 2:
        ranked_v = sorted(
            by_village.items(),
            key=lambda kv: (kv[1]["high"], kv[1]["stress_sum"] / kv[1]["total"]),
            reverse=True,
        )
        top_v, top_stats = ranked_v[0]
        low_v, low_stats = ranked_v[-1]
        if top_stats["high"] > low_stats["high"]:
            insights.append(
                f"{top_v} village has a higher number of high-stress fields ({top_stats['high']}) "
                f"than {low_v} ({low_stats['high']})."
            )
        else:
            insights.append(
                f"Average stress score is highest in {top_v} ({top_stats['stress_sum'] / top_stats['total']:.3f}) "
                f"and lowest in {low_v} ({low_stats['stress_sum'] / low_stats['total']:.3f})."
            )
    elif len(by_village) == 1:
        only_v, only_s = next(iter(by_village.items()))
        insights.append(
            f"In {only_v}, {only_s['high']} of {only_s['total']} monitored fields are under high crop stress."
        )

    high_records = [r for r in latest_records if _is_high_stress(r["predicted_stress_risk"])]
    if high_records:
        crop_high = defaultdict(int)
        for r in high_records:
            crop_high[r["crop_type"]] += 1
        top_crop, top_crop_cnt = max(crop_high.items(), key=lambda kv: kv[1])
        share_pct = round(100.0 * top_crop_cnt / len(high_records), 1)
        insights.append(
            f"{top_crop} fields account for the largest share of high-stress fields "
            f"({top_crop_cnt} of {len(high_records)} high-stress fields, {share_pct}%)."
        )
    else:
        insights.append("No fields in the current selection are classified as High stress.")

    dates = sorted({o["observation_date"] for o in all_observations})
    if len(dates) >= 2:
        prev_date, curr_date = dates[-2], dates[-1]
        by_field_date: Dict[int, Dict[str, Dict[str, Any]]] = defaultdict(dict)
        for o in all_observations:
            by_field_date[o["field_id"]][o["observation_date"]] = o

        declining_sm = 0
        compared = 0
        sm_deltas: List[float] = []
        prev_attn = 0
        curr_attn = 0

        for fid, dmap in by_field_date.items():
            if prev_date in dmap and curr_date in dmap:
                compared += 1
                delta = dmap[curr_date]["soil_moisture_m3_m3"] - dmap[prev_date]["soil_moisture_m3_m3"]
                sm_deltas.append(delta)
                if delta < 0:
                    declining_sm += 1
            if prev_date in dmap and dmap[prev_date]["priority_tier"] == "High Priority":
                prev_attn += 1
            if curr_date in dmap and dmap[curr_date]["priority_tier"] == "High Priority":
                curr_attn += 1

        if compared > 0:
            avg_delta = sum(sm_deltas) / compared
            if declining_sm > 0:
                insights.append(
                    f"{declining_sm} of {compared} fields show declining soil moisture between {prev_date} and {curr_date} "
                    f"(average change: {avg_delta:+.3f} m³/m³)."
                )
            if curr_attn > prev_attn:
                insights.append(
                    f"Fields requiring High Priority irrigation increased from {prev_attn} ({prev_date}) to {curr_attn} ({curr_date})."
                )
            elif curr_attn < prev_attn:
                insights.append(
                    f"Fields requiring High Priority irrigation decreased from {prev_attn} ({prev_date}) to {curr_attn} ({curr_date})."
                )

    top_priority = max(latest_records, key=lambda r: r["irrigation_priority_score"])
    water_info = top_priority["water_recommendation"]
    water_str = (
        f" (est. {water_info['water_m3']} m³ / {water_info['water_litres']:,} L)"
        if water_info.get("calculable")
        else ""
    )
    insights.append(
        f"Top irrigation priority: {top_priority['farmer_name']} — {top_priority['field_code']} "
        f"({top_priority['village_name']}, {top_priority['crop_type']}), score {top_priority['irrigation_priority_score']}/100{water_str}."
    )

    return insights


def build_dashboard_analytics(
    mandal_id: Optional[int] = None,
    village_id: Optional[int] = None,
    crop_type: Optional[str] = None,
    stress_category: Optional[str] = None,
    priority_category: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
) -> Dict[str, Any]:
    """Build complete dashboard summary, charts, ranked farmer/field lists, and insights."""
    raw = fetch_observations_with_predictions(
        mandal_id=mandal_id,
        village_id=village_id,
        crop_type=crop_type,
        date_from=date_from,
        date_to=date_to,
    )
    all_obs = raw["observations"]

    latest_by_field: Dict[int, Dict[str, Any]] = {}
    grouped_obs: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
    for o in all_obs:
        grouped_obs[o["field_id"]].append(o)

    for fid, obs_list in grouped_obs.items():
        obs_list.sort(key=lambda x: (x["observation_date"], x["observation_id"]))
        latest_by_field[fid] = dict(obs_list[-1])
        if len(obs_list) >= 2:
            latest_by_field[fid]["moisture_delta"] = round(
                obs_list[-1]["soil_moisture_m3_m3"] - obs_list[-2]["soil_moisture_m3_m3"], 3
            )
            latest_by_field[fid]["stress_delta"] = round(
                obs_list[-1]["predicted_stress_index"] - obs_list[-2]["predicted_stress_index"], 3
            )
        else:
            latest_by_field[fid]["moisture_delta"] = None
            latest_by_field[fid]["stress_delta"] = None

    latest_records = list(latest_by_field.values())

    matching_field_ids = set()
    filtered_latest: List[Dict[str, Any]] = []
    for rec in latest_records:
        if stress_category and stress_category.lower() != "all":
            sc = stress_category.lower()
            if sc == "high" and rec["predicted_stress_risk"] not in {"High", "Very High"}:
                continue
            if sc in {"medium", "moderate"} and rec["predicted_stress_risk"] != "Moderate":
                continue
            if sc == "low" and rec["predicted_stress_risk"] != "Low":
                continue
        if priority_category and priority_category.lower() != "all":
            pc = priority_category.lower()
            if pc in {"high priority", "medium priority", "low priority"} and pc != rec["priority_tier"].lower():
                if rec["irrigation_priority_category"].lower() != pc:
                    continue
            elif pc == "critical priority" and rec["irrigation_priority_category"].lower() != "critical priority":
                continue
        filtered_latest.append(rec)
        matching_field_ids.add(rec["field_id"])

    filtered_obs = [o for o in all_obs if o["field_id"] in matching_field_ids]

    # Rank filtered fields globally by irrigation priority score then stress score
    ranked_fields = sorted(
        filtered_latest,
        key=lambda r: (r["irrigation_priority_score"], r["predicted_stress_index"]),
        reverse=True,
    )
    total_ranked = len(ranked_fields)
    for idx, rec in enumerate(ranked_fields, start=1):
        rec["urgency_rank"] = idx
        rec["total_ranked_fields"] = total_ranked

    villages_set = {r["village_name"] for r in ranked_fields}
    mandals_set = {r["mandal_name"] for r in ranked_fields}
    farmers_set = {r["farmer_id"] for r in ranked_fields}
    total_area = round(sum(r["area_acres"] for r in ranked_fields), 2)

    low_cnt = sum(1 for r in ranked_fields if r["stress_display"] == "Low")
    mod_cnt = sum(1 for r in ranked_fields if r["stress_display"] == "Medium")
    high_cnt = sum(1 for r in ranked_fields if r["stress_display"] == "High")
    attn_cnt = sum(1 for r in ranked_fields if r["priority_tier"] == "High Priority")

    n_rec = len(ranked_fields)
    avg_sm = round(sum(r["soil_moisture_m3_m3"] for r in ranked_fields) / n_rec, 3) if n_rec else None
    avg_stress = round(sum(r["predicted_stress_index"] for r in ranked_fields) / n_rec, 3) if n_rec else None
    avg_prio = round(sum(r["irrigation_priority_score"] for r in ranked_fields) / n_rec, 1) if n_rec else None

    recent_alerts = [
        r for r in ranked_fields
        if _is_high_stress(r["predicted_stress_risk"]) or r["priority_tier"] == "High Priority"
    ][:8]

    # Village-wise aggregation (including unique farmer counts)
    v_agg: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
        "village_id": None, "village_name": "", "mandal_id": None, "mandal_name": "",
        "farmers": set(), "fields": 0, "area_acres": 0.0,
        "low": 0, "moderate": 0, "high": 0,
        "stress_sum": 0.0, "sm_sum": 0.0, "temp_sum": 0.0, "hum_sum": 0.0, "rain_sum": 0.0,
        "prio_sum": 0.0, "high_prio": 0, "med_prio": 0, "low_prio": 0,
    })
    for r in ranked_fields:
        v = v_agg[r["village_name"]]
        v["village_id"] = r["village_id"]
        v["village_name"] = r["village_name"]
        v["mandal_id"] = r["mandal_id"]
        v["mandal_name"] = r["mandal_name"]
        v["farmers"].add(r["farmer_id"])
        v["fields"] += 1
        v["area_acres"] += r["area_acres"]
        v[_stress_bucket(r["predicted_stress_risk"]).lower()] += 1
        v["stress_sum"] += r["predicted_stress_index"]
        v["sm_sum"] += r["soil_moisture_m3_m3"]
        v["temp_sum"] += r["air_temperature_c"]
        v["hum_sum"] += r["relative_humidity_pct"]
        v["rain_sum"] += r["rainfall_mm_day"]
        v["prio_sum"] += r["irrigation_priority_score"]
        if r["priority_tier"] == "High Priority":
            v["high_prio"] += 1
        elif r["priority_tier"] == "Medium Priority":
            v["med_prio"] += 1
        else:
            v["low_prio"] += 1

    village_comparison = sorted(
        [
            {
                "village_id": v["village_id"],
                "village_name": v["village_name"],
                "mandal_id": v["mandal_id"],
                "mandal_name": v["mandal_name"],
                "total_farmers": len(v["farmers"]),
                "total_fields": v["fields"],
                "area_acres": round(v["area_acres"], 2),
                "low_stress": v["low"],
                "moderate_stress": v["moderate"],
                "high_stress": v["high"],
                "high_priority_cases": v["high_prio"],
                "medium_priority_cases": v["med_prio"],
                "low_priority_cases": v["low_prio"],
                "irrigation_attention": v["high_prio"],
                "avg_stress_index": round(v["stress_sum"] / v["fields"], 3),
                "avg_soil_moisture": round(v["sm_sum"] / v["fields"], 3),
                "avg_air_temp_c": round(v["temp_sum"] / v["fields"], 1),
                "avg_humidity_pct": round(v["hum_sum"] / v["fields"], 1),
                "avg_rainfall_mm": round(v["rain_sum"] / v["fields"], 2),
                "avg_priority_score": round(v["prio_sum"] / v["fields"], 1),
            }
            for v in v_agg.values()
        ],
        key=lambda x: (x["high_priority_cases"], x["avg_stress_index"]),
        reverse=True,
    )

    # Mandal-wise aggregation
    m_agg: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
        "mandal_id": None, "mandal_name": "", "district": "",
        "villages": set(), "farmers": set(), "fields": 0, "area_acres": 0.0,
        "low": 0, "moderate": 0, "high": 0, "stress_sum": 0.0, "prio_sum": 0.0, "sm_sum": 0.0, "attn": 0,
    })
    for r in ranked_fields:
        m = m_agg[r["mandal_name"]]
        m["mandal_id"] = r["mandal_id"]
        m["mandal_name"] = r["mandal_name"]
        m["district"] = r["district"]
        m["villages"].add(r["village_id"])
        m["farmers"].add(r["farmer_id"])
        m["fields"] += 1
        m["area_acres"] += r["area_acres"]
        m[_stress_bucket(r["predicted_stress_risk"]).lower()] += 1
        m["stress_sum"] += r["predicted_stress_index"]
        m["prio_sum"] += r["irrigation_priority_score"]
        m["sm_sum"] += r["soil_moisture_m3_m3"]
        if r["priority_tier"] == "High Priority":
            m["attn"] += 1

    mandal_comparison = sorted(
        [
            {
                "mandal_id": m["mandal_id"],
                "mandal_name": m["mandal_name"],
                "district": m["district"],
                "total_villages": len(m["villages"]),
                "total_farmers": len(m["farmers"]),
                "total_fields": m["fields"],
                "area_acres": round(m["area_acres"], 2),
                "low_stress": m["low"],
                "moderate_stress": m["moderate"],
                "high_stress": m["high"],
                "irrigation_attention": m["attn"],
                "avg_stress_index": round(m["stress_sum"] / m["fields"], 3),
                "avg_priority_score": round(m["prio_sum"] / m["fields"], 1),
                "avg_soil_moisture": round(m["sm_sum"] / m["fields"], 3),
            }
            for m in m_agg.values()
        ],
        key=lambda x: x["avg_stress_index"],
        reverse=True,
    )

    # Crop-wise aggregation
    c_agg: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
        "crop_type": "", "fields": 0, "area_acres": 0.0,
        "low": 0, "moderate": 0, "high": 0, "stress_sum": 0.0, "sm_sum": 0.0, "prio_sum": 0.0,
    })
    for r in ranked_fields:
        c = c_agg[r["crop_type"]]
        c["crop_type"] = r["crop_type"]
        c["fields"] += 1
        c["area_acres"] += r["area_acres"]
        c[_stress_bucket(r["predicted_stress_risk"]).lower()] += 1
        c["stress_sum"] += r["predicted_stress_index"]
        c["sm_sum"] += r["soil_moisture_m3_m3"]
        c["prio_sum"] += r["irrigation_priority_score"]

    crop_comparison = sorted(
        [
            {
                "crop_type": c["crop_type"],
                "total_fields": c["fields"],
                "area_acres": round(c["area_acres"], 2),
                "low_stress": c["low"],
                "moderate_stress": c["moderate"],
                "high_stress": c["high"],
                "avg_stress_index": round(c["stress_sum"] / c["fields"], 3),
                "avg_soil_moisture": round(c["sm_sum"] / c["fields"], 3),
                "avg_priority_score": round(c["prio_sum"] / c["fields"], 1),
            }
            for c in c_agg.values()
        ],
        key=lambda x: x["avg_stress_index"],
        reverse=True,
    )

    tier_counts = {"High Priority": 0, "Medium Priority": 0, "Low Priority": 0}
    for r in ranked_fields:
        tier_counts[r["priority_tier"]] += 1

    d_agg: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
        "count": 0, "stress_sum": 0.0, "sm_sum": 0.0, "temp_sum": 0.0,
        "hum_sum": 0.0, "rain_sum": 0.0, "high_cnt": 0, "attn_cnt": 0,
    })
    for o in filtered_obs:
        d = d_agg[o["observation_date"]]
        d["count"] += 1
        d["stress_sum"] += o["predicted_stress_index"]
        d["sm_sum"] += o["soil_moisture_m3_m3"]
        d["temp_sum"] += o["air_temperature_c"]
        d["hum_sum"] += o["relative_humidity_pct"]
        d["rain_sum"] += o["rainfall_mm_day"]
        if _is_high_stress(o["predicted_stress_risk"]):
            d["high_cnt"] += 1
        if o["priority_tier"] == "High Priority":
            d["attn_cnt"] += 1

    historical_trends = [
        {
            "date": dt,
            "observations": d["count"],
            "avg_stress_index": round(d["stress_sum"] / d["count"], 3),
            "avg_soil_moisture": round(d["sm_sum"] / d["count"], 3),
            "avg_air_temp_c": round(d["temp_sum"] / d["count"], 1),
            "avg_humidity_pct": round(d["hum_sum"] / d["count"], 1),
            "avg_rainfall_mm": round(d["rain_sum"] / d["count"], 2),
            "high_stress_fields": d["high_cnt"],
            "irrigation_attention_fields": d["attn_cnt"],
        }
        for dt, d in sorted(d_agg.items(), key=lambda kv: kv[0])
    ]

    insights = _generate_insights(ranked_fields, filtered_obs)

    # Build one-row-per-farmer summary for Village Officer Farmers Table
    farmer_groups: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
    for r in ranked_fields:
        farmer_groups[r["farmer_id"]].append(r)

    stress_rank_order = {"High": 3, "Medium": 2, "Low": 1, "Unavailable": 0}
    farmer_directory: List[Dict[str, Any]] = []

    conn_f = get_connection()
    cur_f: Any = conn_f.cursor(dictionary=True)
    try:
        cur_f.execute("""
            SELECT f.farmer_id, f.farmer_name, f.phone,
                   v.village_id, v.village_name, m.mandal_id, m.mandal_name
            FROM farmers f
            JOIN villages v ON f.village_id = v.village_id
            JOIN mandals m ON v.mandal_id = m.mandal_id
            ORDER BY f.farmer_id ASC
        """)
        all_farmers = cur_f.fetchall()
    finally:
        cur_f.close()
        conn_f.close()

    # Fetch recent Village Officer field actions & follow-ups for Mandal monitoring
    recent_officer_actions: List[Dict[str, Any]] = []
    conn_act = get_connection()
    cur_act: Any = conn_act.cursor(dictionary=True)
    try:
        ensure_decisions_table(conn_act)
        act_where = []
        act_params: List[Any] = []
        if mandal_id is not None:
            act_where.append("m.mandal_id = %s")
            act_params.append(mandal_id)
        if village_id is not None:
            act_where.append("v.village_id = %s")
            act_params.append(village_id)
        act_where_sql = ("WHERE " + " AND ".join(act_where)) if act_where else ""
        cur_act.execute(
            f"""
            SELECT d.decision_id, d.field_id, d.decision_status, d.applied_water_m3,
                   d.officer_notes, d.follow_up_date, d.decided_at,
                   fl.field_name, fl.crop_type, f.farmer_id, f.farmer_name,
                   v.village_name, m.mandal_name
            FROM irrigation_decisions d
            JOIN fields fl ON d.field_id = fl.field_id
            JOIN farmers f ON fl.farmer_id = f.farmer_id
            JOIN villages v ON f.village_id = v.village_id
            JOIN mandals m ON v.mandal_id = m.mandal_id
            {act_where_sql}
            ORDER BY d.decision_id DESC
            LIMIT 15
            """,
            tuple(act_params),
        )
        for ar in cur_act.fetchall():
            if ar.get("applied_water_m3") is not None:
                ar["applied_water_m3"] = float(ar["applied_water_m3"])
            if ar.get("follow_up_date") is not None:
                ar["follow_up_date"] = str(ar["follow_up_date"])
            if ar.get("decided_at") is not None:
                ar["decided_at"] = str(ar["decided_at"])
            ar["field_code"] = f"FLD-{ar['field_id']:03d}"
            recent_officer_actions.append(ar)
    finally:
        cur_act.close()
        conn_act.close()

    has_field_filters = bool(
        (crop_type and crop_type.lower() != "all")
        or (stress_category and stress_category.lower() != "all")
        or (priority_category and priority_category.lower() != "all")
    )

    for f_row in all_farmers:
        fid = f_row["farmer_id"]
        if mandal_id is not None and f_row["mandal_id"] != mandal_id:
            continue
        if village_id is not None and f_row["village_id"] != village_id:
            continue

        f_crops = farmer_groups.get(fid, [])
        if not f_crops and has_field_filters:
            continue

        if f_crops:
            crop_names: List[str] = []
            for fc in f_crops:
                if fc["crop_type"] not in crop_names:
                    crop_names.append(fc["crop_type"])
            total_acres = round(sum(float(fc["area_acres"] or 0.0) for fc in f_crops), 2)
            total_ha = round(total_acres * 0.404686, 1)
            worst_stress = max(
                (fc["stress_display"] for fc in f_crops),
                key=lambda s: stress_rank_order.get(s, 0),
            )
            primary_field_id = f_crops[0]["field_id"]
            primary_priority_score = f_crops[0]["irrigation_priority_score"]
            primary_priority_tier = f_crops[0]["priority_tier"]
            crops_display = ", ".join(crop_names)
        else:
            crop_names = []
            total_acres = 0.0
            total_ha = 0.0
            worst_stress = "Unavailable"
            primary_field_id = None
            primary_priority_score = None
            primary_priority_tier = "Unavailable"
            crops_display = "No crops"

        farmer_directory.append({
            "farmer_id": fid,
            "farmer_code": f"F{fid:03d}",
            "farmer_alt_code": f"FRM-{fid:03d}",
            "farmer_name": f_row["farmer_name"],
            "phone": f_row["phone"],
            "village_id": f_row["village_id"],
            "village_name": f_row["village_name"],
            "mandal_id": f_row["mandal_id"],
            "mandal_name": f_row["mandal_name"],
            "crops": crop_names,
            "crops_display": crops_display,
            "total_area_acres": total_acres,
            "total_area_ha": total_ha,
            "stress_status": worst_stress,
            "primary_field_id": primary_field_id,
            "primary_priority_score": primary_priority_score,
            "primary_priority_tier": primary_priority_tier,
        })

    return {
        "status": "success",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "filters_applied": {
            "mandal_id": mandal_id,
            "village_id": village_id,
            "crop_type": crop_type or "All",
            "stress_category": stress_category or "All",
            "priority_category": priority_category or "All",
            "date_from": str(date_from) if date_from else None,
            "date_to": str(date_to) if date_to else None,
        },
        "data_transparency": {
            "records_source": f"{get_db_backend().upper()} cropcare_db",
            "ml_model_notice": bundle.get("dataset_notice", "Synthetic demonstration data; not field-validated"),
            "priority_notice": bundle.get("priority_method", "Illustrative rule-based score"),
            "saved_report_observations": sum(1 for o in filtered_obs if o["prediction_source"] == "saved_db_report"),
            "model_scored_observations": sum(1 for o in filtered_obs if o["prediction_source"] == "live_ml_model_on_db_observation"),
        },
        "summary": {
            "total_villages": len(villages_set),
            "total_mandals": len(mandals_set),
            "total_farmers": len(farmers_set),
            "total_fields": n_rec,
            "total_cultivated_acres": total_area,
            "low_stress_fields": low_cnt,
            "moderate_stress_fields": mod_cnt,
            "high_stress_fields": high_cnt,
            "irrigation_attention_fields": attn_cnt,
            "high_priority_count": tier_counts["High Priority"],
            "medium_priority_count": tier_counts["Medium Priority"],
            "low_priority_count": tier_counts["Low Priority"],
            "avg_soil_moisture": avg_sm,
            "avg_stress_index": avg_stress,
            "avg_priority_score": avg_prio,
        },
        "recent_alerts": recent_alerts,
        "recent_officer_actions": recent_officer_actions,
        "insights": insights,
        "contributing_factors": get_contributing_factors(top_n=8),
        "charts": {
            "village_stress": village_comparison,
            "mandal_stress": mandal_comparison,
            "crop_stress": crop_comparison,
            "stress_distribution": {"Low": low_cnt, "Medium": mod_cnt, "High": high_cnt},
            "priority_distribution": tier_counts,
            "historical_trends": historical_trends,
            "irrigation_ranking": ranked_fields,
        },
        "field_records": ranked_fields,
        "farmer_directory": farmer_directory,
    }


def get_field_detail(field_id: int) -> Optional[Dict[str, Any]]:
    """Return complete field metadata, urgency rank across all fields, water recommendation, and history."""
    all_analytics = build_dashboard_analytics()
    ranked_match = next((r for r in all_analytics["field_records"] if r["field_id"] == field_id), None)

    raw = fetch_observations_with_predictions()
    field_meta = next((f for f in raw["fields"] if f["field_id"] == field_id), None)
    if not field_meta:
        return None

    history = [o for o in raw["observations"] if o["field_id"] == field_id]
    history.sort(key=lambda x: (x["observation_date"], x["observation_id"]), reverse=True)

    latest = ranked_match or (history[0] if history else None)
    return {
        "status": "success",
        "field": {
            **field_meta,
            "farmer_code": f"FRM-{field_meta['farmer_id']:03d}",
            "field_code": f"FLD-{field_meta['field_id']:03d}",
            "area_acres": round(_to_float(field_meta["area_acres"]), 2),
        },
        "latest": latest,
        "history": history,
        "contributing_factors": get_contributing_factors(top_n=8),
        "total_monitored_fields": len(all_analytics["field_records"]),
    }


def _opt_float(val: Any, digits: int = 2) -> Optional[float]:
    if val is None:
        return None
    return round(float(val), digits)


def _ensure_prediction_history_table() -> None:
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS prediction_history (
                history_id INT NOT NULL AUTO_INCREMENT,
                farmer_id INT NOT NULL,
                field_id INT NOT NULL,
                crop_type VARCHAR(50) NOT NULL,
                observation_id INT NOT NULL,
                predicted_stress_risk VARCHAR(30) NOT NULL,
                predicted_stress_index DECIMAL(5,3) NOT NULL,
                irrigation_priority_score DECIMAL(5,1) NOT NULL,
                irrigation_priority_category VARCHAR(40) NOT NULL,
                model_version VARCHAR(30) NOT NULL,
                predicted_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (history_id),
                KEY idx_ph_farmer (farmer_id, predicted_at DESC)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)
        conn.commit()
    finally:
        cur.close()
        conn.close()


def _record_prediction_history(rows: List[Dict[str, Any]]) -> None:
    if not rows:
        return
    _ensure_prediction_history_table()
    conn = get_connection()
    cur = conn.cursor()
    try:
        for row in rows:
            cur.execute("""
                INSERT INTO prediction_history (
                    farmer_id, field_id, crop_type, observation_id,
                    predicted_stress_risk, predicted_stress_index,
                    irrigation_priority_score, irrigation_priority_category, model_version
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                row["farmer_id"],
                row["field_id"],
                row["crop_type"],
                row["observation_id"],
                row["predicted_stress_risk"],
                row["predicted_stress_index"],
                row["irrigation_priority_score"],
                row["irrigation_priority_category"],
                row["model_version"],
            ))
        conn.commit()
    finally:
        cur.close()
        conn.close()


def get_farmer_prediction_history(farmer_id: int, limit: int = 30) -> List[Dict[str, Any]]:
    _ensure_prediction_history_table()
    conn = get_connection()
    cur: Any = conn.cursor(dictionary=True)
    try:
        cur.execute("""
            SELECT ph.*, fl.field_name, fo.observation_date
            FROM prediction_history ph
            JOIN fields fl ON ph.field_id = fl.field_id
            JOIN field_observations fo ON ph.observation_id = fo.observation_id
            WHERE ph.farmer_id = %s
            ORDER BY ph.predicted_at DESC, ph.history_id DESC
            LIMIT %s
        """, (farmer_id, limit))
        rows = cur.fetchall()
        for r in rows:
            r["predicted_at"] = str(r["predicted_at"])
            r["observation_date"] = str(r["observation_date"])
            r["predicted_stress_index"] = float(r["predicted_stress_index"])
            r["irrigation_priority_score"] = float(r["irrigation_priority_score"])
        return rows
    finally:
        cur.close()
        conn.close()


def get_farmer_multi_crop_analysis(
    farmer_id: int,
    selected_field_id: Optional[int] = None,
    lang: str = "en",
    rain_override_mm: Optional[float] = None,
) -> Optional[Dict[str, Any]]:
    """
    Retrieve all fields/crops for a farmer, run independent ML & water analysis per crop,
    rank irrigation urgency, allocate relative water %, fetch 24h rainfall forecast,
    recommend crop-specific irrigation methods, and build an officer action plan.
    """
    conn = get_connection()
    cur: Any = conn.cursor(dictionary=True)
    try:
        cur.execute("""
            SELECT
                f.farmer_id, f.farmer_name, f.phone,
                v.village_id, v.village_name,
                m.mandal_id, m.mandal_name,
                d.district_id, d.district_name AS district,
                s.state_name AS state
            FROM farmers f
            JOIN villages v ON f.village_id = v.village_id
            JOIN mandals m ON v.mandal_id = m.mandal_id
            JOIN districts d ON m.district_id = d.district_id
            JOIN states s ON d.state_id = s.state_id
            WHERE f.farmer_id = %s
        """, (farmer_id,))
        farmer = cur.fetchone()
        if not farmer:
            return None

        cur.execute("""
            SELECT
                fl.field_id, fl.field_name, fl.area_acres, fl.crop_type,
                fl.soil_type, fl.irrigation_method, fl.growth_stage
            FROM fields fl
            WHERE fl.farmer_id = %s
            ORDER BY fl.field_id ASC
        """, (farmer_id,))
        fields = cur.fetchall()

        cur.execute("""
            SELECT
                fo.*,
                ar.report_id, ar.predicted_stress_risk, ar.predicted_stress_index,
                ar.irrigation_priority_score, ar.irrigation_priority_category, ar.analyzed_at
            FROM field_observations fo
            JOIN fields fl ON fo.field_id = fl.field_id
            LEFT JOIN (
                SELECT r1.*
                FROM analysis_reports r1
                INNER JOIN (
                    SELECT observation_id, MAX(report_id) AS max_rid
                    FROM analysis_reports
                    GROUP BY observation_id
                ) latest ON r1.report_id = latest.max_rid
            ) ar ON fo.observation_id = ar.observation_id
            WHERE fl.farmer_id = %s
            ORDER BY fo.observation_date ASC, fo.observation_id ASC
        """, (farmer_id,))
        raw_obs = cur.fetchall()
    finally:
        cur.close()
        conn.close()

    obs_by_field: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
    for o in raw_obs:
        obs_by_field[o["field_id"]].append(o)

    crops_analyzed: List[Dict[str, Any]] = []
    for fl in fields:
        fid = fl["field_id"]
        f_obs_list = obs_by_field.get(fid, [])
        latest_raw = f_obs_list[-1] if f_obs_list else None

        area = _opt_float(fl["area_acres"], 2)
        crop_type = (fl["crop_type"] or "").strip() or None
        soil_type = (fl["soil_type"] or "").strip() or None
        irrigation_method = (fl["irrigation_method"] or "").strip() or None
        growth_stage = (fl["growth_stage"] or "").strip() or None

        missing_fields: List[str] = []
        if not crop_type:
            missing_fields.append("crop_type")
        if not growth_stage:
            missing_fields.append("growth_stage")
        if area is None or area <= 0:
            missing_fields.append("area_acres")

        if latest_raw is None:
            missing_fields.append("field_observation")
            sm = soil_t = air_t = hum = rain = et0 = act_et = ndvi = ph = oc = n_val = p_val = k_val = ec = None
            obs_date = None
            irrigated_7d = None
        else:
            sm = _opt_float(latest_raw["soil_moisture_m3_m3"], 3)
            soil_t = _opt_float(latest_raw["soil_temperature_c"], 2)
            air_t = _opt_float(latest_raw["air_temperature_c"], 2)
            hum = _opt_float(latest_raw["relative_humidity_pct"], 2)
            rain = _opt_float(latest_raw["rainfall_mm_day"], 2)
            et0 = _opt_float(latest_raw["et0_mm_day"], 2)
            act_et = _opt_float(latest_raw["actual_et_mm_day"], 2)
            ndvi = _opt_float(latest_raw["ndvi"], 3)
            ph = _opt_float(latest_raw["soil_ph"], 2)
            oc = _opt_float(latest_raw["soil_organic_carbon_pct"], 2)
            n_val = _opt_float(latest_raw["nitrogen_kg_ha"], 2)
            p_val = _opt_float(latest_raw["phosphorus_kg_ha"], 2)
            k_val = _opt_float(latest_raw["potassium_kg_ha"], 2)
            ec = _opt_float(latest_raw["electrical_conductivity_ds_m"], 2)
            obs_date = str(latest_raw["observation_date"])
            irrigated_7d = bool(latest_raw["irrigated_in_last_7_days"]) if latest_raw["irrigated_in_last_7_days"] is not None else False
            if sm is None:
                missing_fields.append("soil_moisture_m3_m3")

        data_complete = len(missing_fields) == 0

        rec: Dict[str, Any] = {
            "field_id": fid,
            "field_code": f"FLD-{fid:03d}",
            "field_name": fl["field_name"],
            "is_selected_field": selected_field_id == fid,
            "crop_type": crop_type or "Unknown",
            "soil_type": soil_type,
            "irrigation_method": irrigation_method,
            "growth_stage": growth_stage,
            "area_acres": area,
            "observation_date": obs_date,
            "soil_moisture_m3_m3": sm,
            "soil_temperature_c": soil_t,
            "air_temperature_c": air_t,
            "relative_humidity_pct": hum,
            "rainfall_mm_day": rain,
            "et0_mm_day": et0,
            "actual_et_mm_day": act_et,
            "ndvi": ndvi,
            "soil_ph": ph,
            "irrigated_in_last_7_days": irrigated_7d,
            "data_complete": data_complete,
            "missing_fields": missing_fields,
        }

        history_to_log: List[Dict[str, Any]] = []
        if data_complete and latest_raw is not None:
            # Always run current active ML pipeline on the latest DB observation (missing optionals passed as None -> SimpleImputer)
            pred = run_stress_prediction({
                "state": farmer["state"],
                "district": farmer["district"],
                "crop_type": crop_type,
                "soil_type": soil_type,
                "irrigation_method": irrigation_method,
                "growth_stage": growth_stage,
                "soil_moisture_m3_m3": sm,
                "soil_temperature_c": soil_t,
                "air_temperature_c": air_t,
                "relative_humidity_pct": hum,
                "rainfall_mm_day": rain,
                "et0_mm_day": et0,
                "actual_et_mm_day": act_et,
                "ndvi": ndvi,
                "soil_ph": ph,
                "soil_organic_carbon_pct": oc,
                "nitrogen_kg_ha": n_val,
                "phosphorus_kg_ha": p_val,
                "potassium_kg_ha": k_val,
                "electrical_conductivity_ds_m": ec,
                "irrigated_in_last_7_days": irrigated_7d,
            })
            rec.update(pred)
            rec["prediction_source"] = "live_ml_model_on_db_observation"
            history_to_log.append({
                "farmer_id": farmer_id,
                "field_id": fid,
                "crop_type": crop_type,
                "observation_id": latest_raw["observation_id"],
                **pred,
            })

            rec["diagnostic_notes"] = _field_diagnostic_notes({
                "soil_moisture_m3_m3": sm,
                "air_temperature_c": air_t if air_t is not None else 0.0,
                "et0_mm_day": et0 if et0 is not None else 0.0,
                "actual_et_mm_day": act_et if act_et is not None else 0.0,
                "ndvi": ndvi if ndvi is not None else 1.0,
                "rainfall_mm_day": rain if rain is not None else 0.0,
                "irrigated_in_last_7_days": bool(irrigated_7d),
            })
            rec["recommended_action"] = derive_recommended_action(
                rec["irrigation_priority_category"],
                rec["predicted_stress_risk"],
                sm if sm is not None else 0.0,
                rain if rain is not None else 0.0,
            )
            rec["water_recommendation"] = calculate_water_requirement(
                area_acres=area,
                soil_moisture_m3_m3=sm,
                et0_mm_day=et0,
                actual_et_mm_day=act_et,
                rainfall_mm_day=rain,
                priority_category=rec["irrigation_priority_category"],
                crop_type=crop_type,
                growth_stage=growth_stage,
                irrigation_method=irrigation_method,
                soil_type=soil_type,
            )
            rec["data_quality"] = assess_data_quality(
                observation_date=obs_date,
                soil_type=soil_type,
                crop_type=crop_type,
                growth_stage=growth_stage,
                soil_moisture_m3_m3=sm,
                et0_mm_day=et0,
                actual_et_mm_day=act_et,
            )
            rec["urgency_score"] = compute_crop_urgency_score(rec)
        else:
            rec["predicted_stress_risk"] = "Unavailable"
            rec["stress_display"] = "Unavailable"
            rec["predicted_stress_index"] = None
            rec["irrigation_priority_score"] = None
            rec["irrigation_priority_category"] = "Verification Required"
            rec["priority_tier"] = "Verification Required"
            rec["prediction_source"] = "incomplete_data"
            rec["diagnostic_notes"] = [
                f"Missing required parameters: {', '.join(missing_fields)}. Cannot run ML stress or water requirement calculation reliably."
            ]
            rec["recommended_action"] = "Collect missing field observations (soil moisture / growth stage) before irrigating."
            rec["water_recommendation"] = {
                "calculable": False,
                "water_m3": None,
                "water_litres": None,
                "reason": f"Cannot calculate water quantity; missing: {', '.join(missing_fields)}.",
            }
            rec["urgency_score"] = -1.0

        # Attach observation timeline for this field (score any unscored historical rows)
        hist_rows: List[Dict[str, Any]] = []
        unscored_indices: List[int] = []
        unscored_payloads: List[Dict[str, Any]] = []

        for h in reversed(f_obs_list):
            h_risk = h.get("predicted_stress_risk")
            h_idx = _opt_float(h.get("predicted_stress_index"), 3)
            h_prio = _opt_float(h.get("irrigation_priority_score"), 1)
            row_item = {
                "observation_date": str(h["observation_date"]),
                "soil_moisture_m3_m3": _opt_float(h["soil_moisture_m3_m3"], 3),
                "air_temperature_c": _opt_float(h["air_temperature_c"], 1),
                "relative_humidity_pct": _opt_float(h["relative_humidity_pct"], 0),
                "rainfall_mm_day": _opt_float(h["rainfall_mm_day"], 2),
                "et0_mm_day": _opt_float(h["et0_mm_day"], 2),
                "actual_et_mm_day": _opt_float(h["actual_et_mm_day"], 2),
                "ndvi": _opt_float(h["ndvi"], 3),
                "stress_display": map_stress_display(str(h_risk)) if h_risk else None,
                "predicted_stress_index": h_idx,
                "irrigation_priority_score": h_prio,
            }
            if (h_risk is None or h_idx is None or h_prio is None) and crop_type and growth_stage:
                unscored_indices.append(len(hist_rows))
                unscored_payloads.append({
                    "state": farmer["state"],
                    "district": farmer["district"],
                    "crop_type": crop_type,
                    "soil_type": soil_type,
                    "irrigation_method": irrigation_method,
                    "growth_stage": growth_stage,
                    "soil_moisture_m3_m3": _opt_float(h["soil_moisture_m3_m3"], 3),
                    "soil_temperature_c": _opt_float(h["soil_temperature_c"], 2),
                    "air_temperature_c": _opt_float(h["air_temperature_c"], 2),
                    "relative_humidity_pct": _opt_float(h["relative_humidity_pct"], 2),
                    "rainfall_mm_day": _opt_float(h["rainfall_mm_day"], 2),
                    "et0_mm_day": _opt_float(h["et0_mm_day"], 2),
                    "actual_et_mm_day": _opt_float(h["actual_et_mm_day"], 2),
                    "ndvi": _opt_float(h["ndvi"], 3),
                    "soil_ph": _opt_float(h["soil_ph"], 2),
                    "soil_organic_carbon_pct": _opt_float(h["soil_organic_carbon_pct"], 2),
                    "nitrogen_kg_ha": _opt_float(h["nitrogen_kg_ha"], 2),
                    "phosphorus_kg_ha": _opt_float(h["phosphorus_kg_ha"], 2),
                    "potassium_kg_ha": _opt_float(h["potassium_kg_ha"], 2),
                    "electrical_conductivity_ds_m": _opt_float(h["electrical_conductivity_ds_m"], 2),
                    "irrigated_in_last_7_days": bool(h["irrigated_in_last_7_days"]) if h["irrigated_in_last_7_days"] is not None else False,
                })
            hist_rows.append(row_item)

        if unscored_payloads:
            scored_hist = run_batch_stress_predictions(unscored_payloads)
            for idx_pos, h_pred in zip(unscored_indices, scored_hist):
                hist_rows[idx_pos]["stress_display"] = h_pred["stress_display"]
                hist_rows[idx_pos]["predicted_stress_index"] = h_pred["predicted_stress_index"]
                hist_rows[idx_pos]["irrigation_priority_score"] = h_pred["irrigation_priority_score"]

        rec["history"] = hist_rows

        crops_analyzed.append(rec)

    _record_prediction_history([
        {
            "farmer_id": farmer_id,
            "field_id": c["field_id"],
            "crop_type": c["crop_type"],
            "observation_id": obs_by_field[c["field_id"]][-1]["observation_id"],
            "predicted_stress_risk": c["predicted_stress_risk"],
            "predicted_stress_index": c["predicted_stress_index"],
            "irrigation_priority_score": c["irrigation_priority_score"],
            "irrigation_priority_category": c["irrigation_priority_category"],
            "model_version": c["model_version"],
        }
        for c in crops_analyzed
        if c.get("data_complete") and c.get("field_id") in obs_by_field
    ])

    # Rank all crops of this farmer from highest to lowest irrigation urgency
    ranked_crops = sorted(
        crops_analyzed,
        key=lambda c: (
            c["data_complete"],
            c["urgency_score"],
            c.get("predicted_stress_index") or -1.0,
        ),
        reverse=True,
    )
    for idx, c in enumerate(ranked_crops, start=1):
        c["farmer_crop_priority"] = idx

    # Fetch Farmer-in-the-Loop irrigation decisions for this farmer's fields
    decisions_by_field: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
    if fields:
        conn_d = get_connection()
        cur_d: Any = conn_d.cursor(dictionary=True)
        try:
            ensure_decisions_table(conn_d)
            fids = [f["field_id"] for f in fields]
            placeholders = ", ".join(["%s"] * len(fids))
            cur_d.execute(
                f"""
                SELECT decision_id, field_id, observation_id, recommended_water_m3,
                       decision_status, applied_water_m3, officer_notes, follow_up_date, decided_at
                FROM irrigation_decisions
                WHERE field_id IN ({placeholders})
                ORDER BY decision_id DESC
                """,
                tuple(fids),
            )
            for d_row in cur_d.fetchall():
                if d_row.get("recommended_water_m3") is not None:
                    d_row["recommended_water_m3"] = float(d_row["recommended_water_m3"])
                if d_row.get("applied_water_m3") is not None:
                    d_row["applied_water_m3"] = float(d_row["applied_water_m3"])
                if d_row.get("follow_up_date") is not None:
                    d_row["follow_up_date"] = str(d_row["follow_up_date"])
                if d_row.get("decided_at") is not None:
                    d_row["decided_at"] = str(d_row["decided_at"])
                decisions_by_field[d_row["field_id"]].append(d_row)
        finally:
            cur_d.close()
            conn_d.close()

    for c in ranked_crops:
        c["decisions"] = decisions_by_field.get(c["field_id"], [])[:5]

    # 24-Hour Rainfall Forecast & Smart Advisory
    if rain_override_mm is not None:
        forecast = {
            "available": True,
            "status_text": "Simulated 24h forecast",
            "rainfall_expected": rain_override_mm >= 1.0,
            "expected_rainfall_mm": round(float(rain_override_mm), 1),
            "forecast_period": "Next 6–18 hours" if rain_override_mm >= 1.0 else "No measurable rainfall windows in next 24h",
            "confidence_pct": 85 if rain_override_mm >= 1.0 else 10,
            "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M IST"),
            "provider": "Rain Scenario Simulation",
        }
    else:
        forecast = fetch_24h_rainfall_forecast(farmer["village_name"], farmer["district"])
    rainfall_advisory = build_rainfall_irrigation_advisory(forecast, ranked_crops)

    # Adjust crop water requirements for reliable 24h forecast rainfall
    forecast_rain_mm = 0.0
    if (
        rainfall_advisory.get("available")
        and rainfall_advisory.get("rainfall_expected")
        and (rainfall_advisory.get("confidence_pct") or 0) >= 50
    ):
        forecast_rain_mm = float(rainfall_advisory.get("expected_rainfall_mm") or 0.0)

    if forecast_rain_mm > 0:
        for c in ranked_crops:
            if c.get("data_complete", True):
                c["water_recommendation"] = calculate_water_requirement(
                    area_acres=c["area_acres"],
                    soil_moisture_m3_m3=c["soil_moisture_m3_m3"],
                    et0_mm_day=c["et0_mm_day"],
                    actual_et_mm_day=c["actual_et_mm_day"],
                    rainfall_mm_day=c["rainfall_mm_day"],
                    priority_category=c["irrigation_priority_category"],
                    crop_type=c["crop_type"],
                    growth_stage=c["growth_stage"],
                    irrigation_method=c["irrigation_method"],
                    soil_type=c["soil_type"],
                    forecast_rain_mm=forecast_rain_mm,
                )
                if rainfall_advisory.get("postpone_irrigation"):
                    c["recommended_action"] = "Stop/wait watering for 24h — rain is expected. Recheck soil after rain."

    # Crop-wise Irrigation Water Allocation (summing to 100%)
    water_allocation = compute_water_allocation(ranked_crops, rainfall_advisory)

    # Crop-specific Recommended Irrigation Methods
    irrigation_methods = [recommend_irrigation_method(c) for c in ranked_crops]

    # Farmer Overview
    distinct_crops = sorted({c["crop_type"] for c in ranked_crops if c["crop_type"] != "Unknown"})
    total_area = round(sum(float(c["area_acres"] or 0.0) for c in ranked_crops), 2)
    farmer_overview = {
        "farmer_id": farmer["farmer_id"],
        "farmer_code": f"FRM-{farmer['farmer_id']:03d}",
        "farmer_name": farmer["farmer_name"],
        "phone": farmer["phone"],
        "village_id": farmer["village_id"],
        "village_name": farmer["village_name"],
        "mandal_name": farmer["mandal_name"],
        "district": farmer["district"],
        "state": farmer["state"],
        "total_cultivated_area_acres": total_area,
        "total_fields": len(ranked_crops),
        "number_of_crops": len(distinct_crops) if distinct_crops else len(ranked_crops),
        "cultivated_crops": distinct_crops,
    }

    action_plan = build_farmer_action_plan(
        farmer_overview,
        ranked_crops,
        water_allocation,
        rainfall_advisory,
    )
    simple_summary = build_simple_farmer_summary(
        farmer_overview,
        ranked_crops,
        water_allocation,
        rainfall_advisory,
        irrigation_methods,
    )

    result = {
        "status": "success",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "model_version": ranked_crops[0].get("model_version") if ranked_crops and ranked_crops[0].get("model_version") else None,
        "farmer": farmer_overview,
        "simple_summary": simple_summary,
        "crops": ranked_crops,
        "water_allocation": water_allocation,
        "rainfall_forecast": rainfall_advisory,
        "irrigation_methods": irrigation_methods,
        "action_plan": action_plan,
        "contributing_factors": get_contributing_factors(top_n=8),
    }
    if lang == "te":
        return localize_farmer_analysis_te(result)
    return result
