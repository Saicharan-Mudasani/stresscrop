"""Agronomic multi-crop prioritisation, relative water allocation, and crop-specific irrigation method recommendations."""

from typing import Any, Dict, List, Optional

from ml_engine import (
    ACRE_TO_M2,
    ROOT_ZONE_DEPTH_MM,
    TARGET_SOIL_MOISTURE,
    get_crop_kc,
    get_soil_profile,
)

CRITICAL_STAGE_WEIGHT: Dict[str, float] = {
    "Flowering": 1.25,
    "Fruiting": 1.20,
    "Vegetative": 1.00,
    "Maturity": 0.80,
}


def compute_crop_urgency_score(crop_record: Dict[str, Any]) -> float:
    """Rank irrigation urgency using priority score, moisture deficit, Kc, and stage sensitivity."""
    if not crop_record.get("data_complete", True):
        return -1.0
    base_prio = float(crop_record.get("irrigation_priority_score") or 0.0)
    sm = float(crop_record.get("soil_moisture_m3_m3") or TARGET_SOIL_MOISTURE)
    stage = crop_record.get("growth_stage") or "Vegetative"
    kc = get_crop_kc(crop_record.get("crop_type"), stage)
    stage_boost = 6.0 if stage in {"Flowering", "Fruiting"} else (2.0 if stage == "Vegetative" else -4.0)
    moisture_urgency = max(0.0, (TARGET_SOIL_MOISTURE - sm) * 40.0)
    return round(base_prio + stage_boost + moisture_urgency * kc * 0.25, 2)


def compute_water_allocation(
    crops: List[Dict[str, Any]],
    forecast: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Dynamically allocate 100% of available irrigation water across a farmer's crops.

    Uses each crop's cultivated area, ETc = ET0 * Kc, soil moisture deficit,
    stress condition, recent rainfall, and reliable 24h forecast rainfall.
    """
    if not crops:
        return {
            "calculable": False,
            "reason": "No crops or plots are registered for this farmer.",
            "water_availability_recorded": False,
            "allocation_label": "Unavailable",
            "items": [],
        }

    incomplete = [c for c in crops if not c.get("data_complete", True)]
    if incomplete:
        missing_names = ", ".join(f"{c['crop_type']} ({c['field_code']})" for c in incomplete)
        return {
            "calculable": False,
            "reason": (
                f"Water allocation cannot be reliably calculated because required soil moisture, growth stage, "
                f"or area data is missing for: {missing_names}."
            ),
            "water_availability_recorded": False,
            "allocation_label": "Allocation Unavailable (Incomplete Field Data)",
            "items": [],
        }

    forecast_rain_mm = 0.0
    if forecast.get("available") and forecast.get("rainfall_expected") and (forecast.get("confidence_pct") or 0) >= 50:
        forecast_rain_mm = 0.70 * float(forecast.get("expected_rainfall_mm") or 0.0)

    weights: List[float] = []
    for c in crops:
        area_m2 = float(c["area_acres"]) * ACRE_TO_M2
        sm = float(c["soil_moisture_m3_m3"])
        et0 = float(c["et0_mm_day"]) if c.get("et0_mm_day") is not None else 5.0
        act_et = float(c["actual_et_mm_day"]) if c.get("actual_et_mm_day") is not None else 3.5
        rain_recent = float(c["rainfall_mm_day"]) if c.get("rainfall_mm_day") is not None else 0.0
        kc = get_crop_kc(c["crop_type"], c["growth_stage"])
        stage_mult = CRITICAL_STAGE_WEIGHT.get(c["growth_stage"], 1.0)
        stress_idx = float(c.get("predicted_stress_index") or 0.0)

        soil_prof = get_soil_profile(c.get("soil_type"))
        soil_def_mm = max(0.0, (soil_prof["field_capacity"] - sm) * soil_prof["root_depth_mm"])
        etc_mm_day = et0 * kc
        et_def_mm = max(0.0, etc_mm_day - act_et)
        net_depth_mm = max(0.0, soil_def_mm + et_def_mm - 0.70 * rain_recent - forecast_rain_mm)

        est_vol_m3 = (net_depth_mm / 1000.0) * area_m2
        urgency_mult = stage_mult * (1.0 + 0.6 * stress_idx)
        weights.append(est_vol_m3 * urgency_mult)

    total_weight = sum(weights)
    maintenance_mode = False
    if total_weight <= 0.0:
        maintenance_mode = True
        weights = [
            float(c["area_acres"])
            * get_crop_kc(c["crop_type"], c["growth_stage"])
            * CRITICAL_STAGE_WEIGHT.get(c["growth_stage"], 1.0)
            * (0.3 + float(c.get("predicted_stress_index") or 0.0))
            for c in crops
        ]
        total_weight = sum(weights) or float(len(crops))

    raw_tenths = [(w / total_weight) * 1000.0 for w in weights]
    floored = [int(x) for x in raw_tenths]
    remainder = 1000 - sum(floored)
    order = sorted(range(len(raw_tenths)), key=lambda i: raw_tenths[i] - floored[i], reverse=True)
    for idx in order[:remainder]:
        floored[idx] += 1

    items: List[Dict[str, Any]] = []
    for i, c in enumerate(crops):
        pct = round(floored[i] / 10.0, 1)
        w_rec = c.get("water_recommendation") or {}
        items.append({
            "field_id": c["field_id"],
            "field_code": c["field_code"],
            "crop_type": c["crop_type"],
            "growth_stage": c["growth_stage"],
            "area_acres": c["area_acres"],
            "allocation_pct": pct,
            "recommended_water_m3": w_rec.get("water_m3") if w_rec.get("calculable") else None,
            "recommended_water_litres": w_rec.get("water_litres") if w_rec.get("calculable") else None,
            "gross_water_m3": w_rec.get("gross_water_m3") if w_rec.get("calculable") else None,
            "gross_water_litres": w_rec.get("gross_water_litres") if w_rec.get("calculable") else None,
            "urgency_rank": c.get("farmer_crop_priority"),
            "rationale": (
                f"{c['area_acres']} ac {c['crop_type']} ({c['growth_stage']}), "
                f"moisture {c['soil_moisture_m3_m3']:.3f} m³/m³, stress {c['stress_display']} ({c['predicted_stress_index']:.2f})"
            ),
        })

    items.sort(key=lambda x: x["allocation_pct"], reverse=True)

    return {
        "calculable": True,
        "water_availability_recorded": False,
        "maintenance_mode": maintenance_mode,
        "allocation_label": "Recommended Relative Allocation of Available Irrigation Water (Total = 100%)",
        "note": (
            "Total farm water availability is not recorded in the database; percentages represent recommended "
            "relative shares calculated from crop ETc (ET0 x Kc), cultivated area, soil moisture deficit, "
            "growth stage, stress score, and rainfall."
        ),
        "total_pct": round(sum(x["allocation_pct"] for x in items), 1),
        "items": items,
    }


def recommend_irrigation_method(crop: Dict[str, Any]) -> Dict[str, Any]:
    """Recommend an agronomically justified irrigation method per crop, soil, stage, area, and infrastructure."""
    crop_type = crop.get("crop_type")
    soil_type = crop.get("soil_type")
    stage = crop.get("growth_stage")
    area = float(crop.get("area_acres") or 0.0)
    current_infra = crop.get("irrigation_method")
    sm = crop.get("soil_moisture_m3_m3")

    if not crop_type or not soil_type or not stage or crop_type == "Unknown":
        return {
            "field_id": crop.get("field_id"),
            "field_code": crop.get("field_code"),
            "crop_type": crop_type or "Unknown",
            "current_infrastructure": current_infra or "Not recorded",
            "recommended_method": "Requires Officer Field Verification (Drip / Furrow / Sprinkler)",
            "why_suitable": "Soil type or crop growth stage data is incomplete, so a single method cannot be confirmed remotely.",
            "precautions": "Verify soil texture, field slope/bunding, and water source capacity on site.",
            "practicality": "Requires officer field verification",
            "verification_needed": True,
        }

    verification_needed = False
    if crop_type == "Paddy":
        method = "Basin Irrigation (Controlled Alternate Wetting & Drying)"
        why = (
            f"Paddy on {soil_type} soil ({area} ac) requires shallow standing or saturated root-zone moisture, "
            f"especially during {stage}. Controlled basin/AWD reduces percolation losses compared to continuous flooding."
        )
        precautions = "Maintain 2–5 cm water depth during critical stages; repair field bunds to prevent seepage."
        if current_infra in {"Canal", "Borewell"}:
            practical = f"Practical with existing {current_infra} water delivery and check-basin bunding."
        else:
            practical = f"Current setup is {current_infra or 'unrecorded'}; verify bunding and water supply capacity."
            verification_needed = True

    elif crop_type == "Chilli":
        if current_infra == "Drip" or soil_type in {"Red", "Sandy", "Loamy"}:
            method = "Drip Irrigation"
            why = (
                f"Chilli on {soil_type} soil during {stage} benefits from drip irrigation, which maintains steady "
                "root-zone moisture while keeping foliage dry to lower fungal wilt risk."
            )
            precautions = "Flush drip laterals regularly, avoid over-wetting near stem collar, and use frequent short cycles."
            practical = (
                "Directly practical with existing Drip infrastructure."
                if current_infra == "Drip"
                else f"Current setup is {current_infra}; if drip emitters are unavailable, use raised-bed Furrow Irrigation."
            )
            verification_needed = current_infra != "Drip"
        else:
            method = "Furrow Irrigation (Raised Beds)"
            why = f"On {soil_type} soil ({area} ac), raised-bed furrows prevent stem waterlogging in Chilli during {stage}."
            precautions = "Avoid submerging plant crowns and avoid overhead spraying during flowering/fruiting."
            practical = f"Practical with {current_infra or 'existing'} supply by shaping ridge-and-furrow beds."

    elif crop_type == "Groundnut":
        if soil_type in {"Sandy", "Red", "Loamy"} and current_infra != "Drip":
            method = "Sprinkler Irrigation"
            why = (
                f"Groundnut on {soil_type} soil ({area} ac, {stage}) needs uniform light moisture without surface crusting "
                "so pegs can penetrate easily."
            )
            precautions = "Avoid heavy flooding during pegging/pod filling and avoid sprinkling in strong midday wind."
            practical = (
                "Directly practical with existing Sprinkler setup."
                if current_infra == "Sprinkler"
                else f"Current setup is {current_infra}; practical with portable sprinklers, otherwise use small Check Basins."
            )
            verification_needed = current_infra != "Sprinkler"
        else:
            method = "Drip Irrigation" if current_infra == "Drip" else "Basin Irrigation (Light Check-Basin)"
            why = f"Suited to {soil_type} soil and {current_infra or 'field'} setup for controlled Groundnut moisture during {stage}."
            precautions = "Avoid prolonged ponding, which causes pod rot in heavier soils."
            practical = f"Practical with current {current_infra or 'recorded'} infrastructure."

    elif crop_type == "Cotton":
        if current_infra == "Drip" or (sm is not None and sm < 0.15 and area <= 4.0):
            method = "Drip Irrigation"
            why = (
                f"For Cotton ({area} ac on {soil_type} soil, {stage}), drip irrigation maximizes scarce water efficiency "
                "and reduces square/boll shedding under moisture stress."
            )
            precautions = "Prevent emitter clogging and taper off irrigation near boll opening / maturity."
            practical = (
                "Directly practical with existing Drip infrastructure."
                if current_infra == "Drip"
                else f"Current setup is {current_infra}; if drip is unavailable, use Alternate Furrow Irrigation."
            )
            verification_needed = current_infra != "Drip"
        else:
            method = "Furrow Irrigation (Alternate Furrow)"
            why = (
                f"On {soil_type} soil ({area} ac), alternate ridge-and-furrow irrigation suits row-planted Cotton "
                f"during {stage} while cutting water use vs flood irrigation."
            )
            precautions = "Maintain surface drainage in Black soil to prevent waterlogging after rain."
            practical = f"Practical for {current_infra or 'existing'} open-field setup without drip hardware."

    elif crop_type == "Maize":
        if soil_type in {"Sandy", "Red"} or current_infra in {"Sprinkler", "Drip"}:
            method = "Sprinkler Irrigation" if current_infra != "Drip" else "Drip Irrigation"
            why = (
                f"On permeable {soil_type} soil ({area} ac), {method.lower()} reduces deep percolation loss "
                f"and supports Maize during {stage}."
            )
            precautions = "Protect moisture during flowering/tasseling; operate sprinklers in calm morning/evening hours."
            practical = (
                f"Directly practical with existing {current_infra} setup."
                if current_infra in {"Sprinkler", "Drip"}
                else f"Current setup is {current_infra}; use short Furrow Irrigation if micro-irrigation is unavailable."
            )
            verification_needed = current_infra not in {"Sprinkler", "Drip"}
        else:
            method = "Furrow Irrigation"
            why = f"Ridge-and-furrow irrigation prevents waterlogging in {soil_type} soil while supplying Maize root zones efficiently during {stage}."
            precautions = "Keep furrows clear and avoid standing water around stalks."
            practical = f"Practical with existing {current_infra or 'field'} infrastructure."

    else:
        method = "Furrow or Micro-Irrigation (Officer Verification)"
        why = f"Recommended based on {soil_type} soil and {stage} stage for {crop_type}."
        precautions = "Avoid over-irrigation and monitor soil moisture 48 hours after irrigation."
        practical = f"Verify compatibility with {current_infra or 'recorded'} field infrastructure."
        verification_needed = True

    return {
        "field_id": crop.get("field_id"),
        "field_code": crop.get("field_code"),
        "crop_type": crop_type,
        "soil_type": soil_type,
        "growth_stage": stage,
        "area_acres": area,
        "current_infrastructure": current_infra or "Not recorded",
        "recommended_method": method,
        "why_suitable": why,
        "precautions": precautions,
        "practicality": practical,
        "verification_needed": verification_needed,
        "tutorial": get_irrigation_tutorial(method, crop_type),
    }


def get_irrigation_tutorial(recommended_method: str, crop_type: Optional[str] = None) -> Dict[str, str]:
    """Return a contextual YouTube tutorial link matching the recommended irrigation method and crop."""
    m_lower = (recommended_method or "").lower()
    crop_q = f"+{crop_type}" if crop_type and crop_type != "Unknown" else ""
    if "drip" in m_lower:
        return {
            "title": f"Drip Irrigation Setup & Scheduling{f' for {crop_type}' if crop_type else ''}",
            "url": f"https://www.youtube.com/results?search_query=drip+irrigation+farming+tutorial{crop_q}",
            "topic": "Drip Irrigation",
        }
    if "sprinkler" in m_lower:
        return {
            "title": f"Sprinkler Irrigation Best Practices{f' for {crop_type}' if crop_type else ''}",
            "url": f"https://www.youtube.com/results?search_query=sprinkler+irrigation+agriculture+tutorial{crop_q}",
            "topic": "Sprinkler Irrigation",
        }
    if "basin" in m_lower or "wetting" in m_lower:
        return {
            "title": "Alternate Wetting & Drying (AWD) / Basin Irrigation for Paddy",
            "url": "https://www.youtube.com/results?search_query=alternate+wetting+and+drying+paddy+irrigation",
            "topic": "Controlled Basin / AWD",
        }
    return {
        "title": f"Alternate Furrow & Ridge Irrigation{f' for {crop_type}' if crop_type else ''}",
        "url": f"https://www.youtube.com/results?search_query=furrow+irrigation+agriculture+tutorial{crop_q}",
        "topic": "Furrow Irrigation",
    }


def build_farmer_action_plan(
    farmer: Dict[str, Any],
    ranked_crops: List[Dict[str, Any]],
    allocation: Dict[str, Any],
    rainfall_advisory: Dict[str, Any],
) -> List[str]:
    """Generate a concise, plain-English officer action plan for this farmer."""
    plan: List[str] = []
    phone_str = f" (Phone: {farmer['phone']})" if farmer.get("phone") else ""

    if ranked_crops:
        top = ranked_crops[0]
        if top.get("data_complete", True):
            plan.append(
                f"Call {farmer['farmer_name']}{phone_str} about {top['crop_type']} ({top['field_code']}) — "
                f"this crop needs water first ({top['priority_tier']}, score {top['irrigation_priority_score']}/100)."
            )
        else:
            plan.append(
                f"Call {farmer['farmer_name']}{phone_str} to collect missing soil moisture or crop stage details for {top['crop_type']} ({top['field_code']})."
            )
    else:
        plan.append(f"Call {farmer['farmer_name']}{phone_str} to add their crop and field details.")
        return plan

    if rainfall_advisory.get("available"):
        if rainfall_advisory.get("postpone_irrigation"):
            plan.append(
                f"Wait before watering: {rainfall_advisory['expected_rainfall_mm']} mm of rain is expected in the next 24 hours "
                f"({rainfall_advisory['forecast_period']}). Check the soil again after rain."
            )
        else:
            plan.append(f"Weather check: {rainfall_advisory['advisory']}")
    else:
        plan.append("Weather update is unavailable right now — check local sky/rain before watering.")

    if allocation.get("calculable") and allocation.get("items"):
        alloc_summary = ", ".join(f"{x['crop_type']} {x['allocation_pct']}%" for x in allocation["items"])
        plan.append(f"Share how to split available water across crops: {alloc_summary}.")
    else:
        plan.append("Collect missing field readings before splitting water across crops.")

    plan.append("Check soil condition and suggest the best watering method shown above.")
    plan.append("Save the farmer's watering decision below and recheck soil moisture in 2 to 3 days.")
    return plan


def build_simple_farmer_summary(
    farmer: Dict[str, Any],
    ranked_crops: List[Dict[str, Any]],
    allocation: Dict[str, Any],
    rainfall_advisory: Dict[str, Any],
    irrigation_methods: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Build a complete, plain-English single-farmer summary for quick officer reading."""
    total_acres = farmer.get("total_cultivated_area_acres", 0)
    crop_count = len(ranked_crops)
    crop_names = ", ".join(farmer.get("cultivated_crops") or []) or "No crops recorded"

    if not ranked_crops:
        return {
            "headline": f"{farmer['farmer_name']} has no fields recorded yet.",
            "overview_text": f"{farmer['farmer_name']} is from {farmer['village_name']} village ({farmer['mandal_name']} mandal). No crop plots are added yet.",
            "crop_summaries": [],
            "weather_text": "Add a field first to get weather and watering advice.",
            "next_step": "Register a field for this farmer.",
        }

    top = ranked_crops[0]
    high_risk_crops = [c for c in ranked_crops if c.get("stress_display") == "High"]
    med_risk_crops = [c for c in ranked_crops if c.get("stress_display") == "Medium"]

    if high_risk_crops:
        headline = f"Urgent: {top['crop_type']} needs water first ({top['priority_tier']})"
    elif med_risk_crops:
        headline = f"Watch closely: {top['crop_type']} has medium stress"
    else:
        headline = "All crops look healthy right now"

    overview_text = (
        f"{farmer['farmer_name']} ({farmer['farmer_code']}) farms {total_acres} acres in "
        f"{farmer['village_name']} village, {farmer['mandal_name']} mandal "
        f"(Phone: {farmer.get('phone') or 'N/A'}). "
        f"Total plots: {crop_count} ({crop_names})."
    )

    method_by_field = {m.get("field_id"): m.get("recommended_method") for m in irrigation_methods}
    alloc_by_field = {a.get("field_id"): a for a in (allocation.get("items") or [])}

    crop_summaries: List[str] = []
    for c in ranked_crops:
        sm_pct = round((c.get("soil_moisture_m3_m3") or 0.0) * 100, 1)
        w_rec = c.get("water_recommendation") or {}
        if w_rec.get("calculable") and (w_rec.get("water_m3") or 0) > 0:
            water_txt = f"Needs about {w_rec['water_m3']} m³ ({w_rec['water_litres']:,} litres) of water"
        elif w_rec.get("calculable"):
            water_txt = "Does not need extra water right now"
        else:
            water_txt = "Water amount needs field check"

        share_info = alloc_by_field.get(c["field_id"])
        share_txt = f" ({share_info['allocation_pct']}% of farm water)" if share_info else ""
        method_txt = method_by_field.get(c["field_id"], "Standard watering")

        crop_summaries.append(
            f"#{c['farmer_crop_priority']} {c['crop_type']} ({c['field_name']}, {c['area_acres']} ac, {c['growth_stage']} stage): "
            f"{c['stress_display']} stress, soil water {sm_pct}%. {water_txt}{share_txt}. "
            f"Best method: {method_txt}. Action: {c['recommended_action']}"
        )

    if rainfall_advisory.get("available"):
        rain_mm = rainfall_advisory.get("expected_rainfall_mm", 0)
        weather_text = (
            f"Next 24h rain forecast: {rain_mm} mm. {rainfall_advisory.get('advisory', '')}"
        )
    else:
        weather_text = "Live weather forecast is unavailable; check local rain before watering."

    next_step = (
        f"Priority #1 is {top['crop_type']} ({top['field_code']}): {top['recommended_action']}"
    )

    return {
        "headline": headline,
        "overview_text": overview_text,
        "crop_summaries": crop_summaries,
        "weather_text": weather_text,
        "next_step": next_step,
    }


TE_CROPS = {
    "Cotton": "పత్తి",
    "Paddy": "వరి",
    "Maize": "మొక్కజొన్న",
    "Chilli": "మిర్చి",
    "Groundnut": "వేరుశెనగ",
}
TE_STAGES = {
    "Vegetative": "పెరుగుదల దశ",
    "Flowering": "పూత దశ",
    "Fruiting": "కాయ దశ",
    "Maturity": "పక్వత దశ",
}
TE_STRESS = {"High": "ఎక్కువ", "Medium": "మధ్యస్థం", "Low": "తక్కువ"}
TE_PRIO = {
    "High Priority": "వెంటనే నీరు పెట్టాలి",
    "Medium Priority": "త్వరలో నీరు పెట్టాలి",
    "Low Priority": "సురక్షితం",
}


def localize_farmer_analysis_te(result: Dict[str, Any]) -> Dict[str, Any]:
    """Localize dynamic farmer analysis text fields into clear Telugu when lang='te'."""
    farmer = result["farmer"]
    crops = result["crops"]
    rain = result["rainfall_forecast"]
    alloc = result["water_allocation"]

    for c in crops:
        c_te = TE_CROPS.get(c["crop_type"], c["crop_type"])
        s_te = TE_STAGES.get(c.get("growth_stage") or "", c.get("growth_stage") or "")
        st_te = TE_STRESS.get(c.get("stress_display") or "", c.get("stress_display") or "")
        pr_te = TE_PRIO.get(c.get("priority_tier") or "", c.get("priority_tier") or "")

        # Translate diagnostic notes
        te_notes = []
        for n in c.get("diagnostic_notes") or []:
            if "very dry" in n:
                te_notes.append("నేల చాలా పొడిగా ఉంది — త్వరగా నీరు పెట్టాలి.")
            elif "getting dry" in n:
                te_notes.append("నేలలో తేమ తగ్గుతోంది.")
            elif "Very hot" in n:
                te_notes.append(f"ఎండ ఎక్కువగా ఉంది ({c.get('air_temperature_c')} °C).")
            elif "not getting enough water" in n:
                te_notes.append("పంటకు అవసరమైనంత నీరు అందడం లేదు.")
            elif "leaves look weak" in n:
                te_notes.append("ఆకులు బలహీనంగా / ఒత్తిడిగా కనిపిస్తున్నాయి.")
            elif "last 7 days" in n:
                te_notes.append("గత 7 రోజుల్లో వర్షం పడలేదు మరియు నీరు పెట్టలేదు.")
            else:
                te_notes.append(n)
        c["diagnostic_notes"] = te_notes

        # Translate recommended_action
        cat = c.get("irrigation_priority_category", "")
        if rain.get("postpone_irrigation"):
            c["recommended_action"] = "24 గంటలు నీరు పెట్టడం ఆపండి — వర్షం పడే అవకాశం ఉంది. వర్షం తర్వాత మళ్ళీ తనిఖీ చేయండి."
        elif cat == "Critical Priority":
            c["recommended_action"] = "వెంటనే నీరు పెట్టండి మరియు 24 గంటల్లో పొలాన్ని పరిశీలించండి."
        elif cat == "High Priority":
            c["recommended_action"] = "1–2 రోజుల్లో నీరు పెట్టండి — నేల పొడిగా ఉంది."
        elif cat == "Moderate Priority":
            c["recommended_action"] = "3–4 రోజుల్లో నీరు పెట్టడానికి సిద్ధం చేయండి."
        else:
            c["recommended_action"] = "ప్రస్తుతం నీరు అవసరం లేదు; సాధారణ పరిశీలన కొనసాగించండి."

        c["crop_type_te"] = c_te
        c["growth_stage_te"] = s_te
        c["stress_display_te"] = st_te
        c["priority_tier_te"] = pr_te

    # Localize weather advisory
    if rain.get("available"):
        if rain.get("postpone_irrigation"):
            rain["advisory"] = "రాబోయే 24 గంటల్లో వర్షం పడే అవకాశం ఉంది. నీరు పెట్టడం ఆపి వర్షం తర్వాత తనిఖీ చేయండి."
            rain["advisory_detail"] = f"అంచనా వర్షం: {rain.get('expected_rainfall_mm')} మి.మీ."
        elif rain.get("rainfall_expected"):
            rain["advisory"] = "తేలికపాటి వర్షం మాత్రమే అవకాశం ఉంది; అవసరమైన పంటలకు నీరు పెట్టండి."
            rain["advisory_detail"] = "నేల పొడిగా ఉన్నందున పూర్తిగా వర్షంపై ఆధారపడవద్దు."
        else:
            rain["advisory"] = "రాబోయే 24 గంటల్లో వర్షం అవకాశం లేదు. అత్యవసర పంటలకు ముందుగా నీరు పెట్టండి."
            rain["advisory_detail"] = "రాబోయే 24 గంటల్లో పొడి వాతావరణం ఉంటుంది."
    else:
        rain["advisory"] = "వాతావరణ సమాచారం అందుబాటులో లేదు; స్థానిక పరిస్థితిని బట్టి నీరు పెట్టండి."

    # Localize simple_summary
    if crops:
        top = crops[0]
        top_c_te = TE_CROPS.get(top["crop_type"], top["crop_type"])
        top_pr_te = TE_PRIO.get(top.get("priority_tier") or "", top.get("priority_tier") or "")
        crop_list_te = ", ".join(str(TE_CROPS.get(str(x), x)) for x in (farmer.get("cultivated_crops") or []) if x)

        if any(x.get("stress_display") == "High" for x in crops):
            headline_te = f"అత్యవసరం: {top_c_te} పంటకు ముందుగా నీరు కావాలి ({top_pr_te})"
        elif any(x.get("stress_display") == "Medium" for x in crops):
            headline_te = f"జాగ్రత్త: {top_c_te} పంటకు మధ్యస్థ ఒత్తిడి ఉంది"
        else:
            headline_te = "అన్ని పంటలు ప్రస్తుతం ఆరోగ్యంగా ఉన్నాయి"

        overview_te = (
            f"{farmer['farmer_name']} ({farmer['farmer_code']}) {farmer['village_name']} గ్రామం, "
            f"{farmer['mandal_name']} మండలంలో {farmer['total_cultivated_area_acres']} ఎకరాలు సాగు చేస్తున్నారు "
            f"(ఫోన్: {farmer.get('phone') or 'N/A'}). మొత్తం పొలాలు: {len(crops)} ({crop_list_te})."
        )

        alloc_by_field = {a.get("field_id"): a for a in (alloc.get("items") or [])}
        method_by_field = {m.get("field_id"): m.get("recommended_method") for m in result["irrigation_methods"]}
        te_crop_sums = []
        for c in crops:
            c_te = TE_CROPS.get(c["crop_type"], c["crop_type"])
            s_te = TE_STAGES.get(c.get("growth_stage") or "", c.get("growth_stage") or "")
            st_te = TE_STRESS.get(c.get("stress_display") or "", c.get("stress_display") or "")
            sm_pct = round((c.get("soil_moisture_m3_m3") or 0.0) * 100, 1)
            w_rec = c.get("water_recommendation") or {}
            if w_rec.get("calculable") and (w_rec.get("water_m3") or 0) > 0:
                w_txt = f"సుమారు {w_rec['water_m3']} ఘ.మీ ({w_rec['water_litres']:,} లీటర్లు) నీరు అవసరం"
            elif w_rec.get("calculable"):
                w_txt = "ప్రస్తుతం అదనపు నీరు అవసరం లేదు"
            else:
                w_txt = "నీటి లెక్కకు పొలం తనిఖీ అవసరం"
            sh = alloc_by_field.get(c["field_id"])
            sh_txt = f" ({sh['allocation_pct']}% నీటి వాటా)" if sh else ""
            te_crop_sums.append(
                f"#{c['farmer_crop_priority']} {c_te} ({c['area_acres']} ఎకరాలు, {s_te}): "
                f"{st_te} ఒత్తిడి, నేల తేమ {sm_pct}%. {w_txt}{sh_txt}. {c['recommended_action']}"
            )

        weather_te = (
            f"రాబోయే 24 గంటల వర్షం: {rain.get('expected_rainfall_mm', 0)} మి.మీ. {rain.get('advisory', '')}"
            if rain.get("available")
            else rain.get("advisory", "")
        )
        next_te = f"మొదటి ప్రాధాన్యత — {top_c_te} ({top['field_code']}): {top['recommended_action']}"

        result["simple_summary"] = {
            "headline": headline_te,
            "overview_text": overview_te,
            "crop_summaries": te_crop_sums,
            "weather_text": weather_te,
            "next_step": next_te,
        }

        result["action_plan"] = [
            f"{farmer['farmer_name']} ({farmer.get('phone') or 'N/A'}) గారికి ఫోన్ చేసి {top_c_te} ({top['field_code']}) గురించి చెప్పండి.",
            rain.get("advisory", ""),
            "పంటల వారీగా నీటి పంపిణీ మరియు సరైన నీటి పద్ధతిని రైతుకు వివరించండి.",
            "రైతు నిర్ణయాన్ని సేవ్ చేసి, 2–3 రోజుల్లో మళ్ళీ నేల తేమను తనిఖీ చేయండి.",
        ]

    return result
