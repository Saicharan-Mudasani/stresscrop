"""Comprehensive backend and API integration tests for GramDrishti AI."""

import os
import sys
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """Create an isolated TestClient backed by a fresh seeded SQLite DB."""
    db_file = tmp_path / "test_cropcare.db"
    monkeypatch.setenv("DB_BACKEND", "sqlite")
    monkeypatch.setenv("SQLITE_DB_PATH", str(db_file))

    import database
    database._SQLITE_INITIALIZED = False

    import app as app_module
    return TestClient(app_module.app)


def test_health_metadata_and_ui_serving(client):
    health = client.get("/health")
    assert health.status_code == 200
    h_json = health.json()
    assert h_json["status"] == "healthy"
    assert h_json["db_backend"] == "sqlite"
    assert h_json["model_loaded"] is True

    meta = client.get("/metadata")
    assert meta.status_code == 200
    assert "feature_columns" in meta.json()

    ui = client.get("/ui/")
    assert ui.status_code == 200
    assert "GramDrishti AI" in ui.text


def test_dashboard_and_fao56_water_balance(client):
    filters = client.get("/api/filters")
    assert filters.status_code == 200
    f_json = filters.json()
    assert len(f_json["villages"]) >= 10
    assert len(f_json["mandals"]) >= 6

    dash = client.get("/api/dashboard")
    assert dash.status_code == 200
    d_json = dash.json()
    assert d_json["summary"]["total_farmers"] == 12
    assert len(d_json["farmer_directory"]) == 12
    first_field = d_json["field_records"][0]
    assert "water_balance" in first_field
    wb = first_field["water_balance"]
    assert 0.0 <= wb["ks_coefficient"] <= 1.0
    assert wb["vpd_kpa"] >= 0.0
    assert wb["taw_mm"] > 0.0


def test_farmer_registration_multi_crop_and_persistence(client):
    payload = {
        "farmer_name": "Test Farmer Kavitha",
        "phone": "9876543210",
        "village_id": 1,
        "field_name": "Kavitha North Plot",
        "area_acres": 3.2,
        "crop_type": "Cotton",
        "soil_type": "Black",
        "irrigation_method": "Drip",
        "growth_stage": "Flowering",
        "observation_date": "2026-11-28",
        "soil_moisture_m3_m3": 0.115,
        "soil_temperature_c": 30.5,
        "air_temperature_c": 37.2,
        "relative_humidity_pct": 42.0,
        "rainfall_mm_day": 0.4,
        "et0_mm_day": 6.0,
        "actual_et_mm_day": 2.4,
        "ndvi": 0.51,
        "soil_ph": 7.1,
        "soil_organic_carbon_pct": 0.65,
        "nitrogen_kg_ha": 190.0,
        "phosphorus_kg_ha": 25.0,
        "potassium_kg_ha": 240.0,
        "electrical_conductivity_ds_m": 0.8,
        "irrigated_in_last_7_days": False,
    }
    reg = client.post("/api/farmers/register", json=payload)
    assert reg.status_code == 200
    r_json = reg.json()
    farmer_id = r_json["farmer_id"]
    field_id = r_json["field_id"]
    assert farmer_id > 12
    assert r_json["farmer_code"] == f"F{farmer_id:03d}"

    # Register a second crop/field for the same existing farmer
    payload2 = {
        **payload,
        "existing_farmer_id": farmer_id,
        "field_name": "Kavitha Borewell Maize",
        "area_acres": 2.0,
        "crop_type": "Maize",
        "soil_type": "Red",
        "irrigation_method": "Sprinkler",
        "growth_stage": "Vegetative",
        "soil_moisture_m3_m3": 0.195,
    }
    reg2 = client.post("/api/farmers/register", json=payload2)
    assert reg2.status_code == 200
    assert reg2.json()["farmer_id"] == farmer_id

    # Verify persistence in dashboard and multi-crop analysis
    dash = client.get("/api/dashboard").json()
    assert any(f["farmer_id"] == farmer_id and f["farmer_name"] == "Test Farmer Kavitha" for f in dash["farmer_directory"])

    analysis = client.get(f"/api/farmers/{farmer_id}/analysis?field_id={field_id}")
    assert analysis.status_code == 200
    a_json = analysis.json()
    assert len(a_json["crops"]) == 2
    assert a_json["water_allocation"]["calculable"] is True
    assert abs(a_json["water_allocation"]["total_pct"] - 100.0) <= 0.2
    assert "simple_summary" in a_json
    assert a_json["simple_summary"]["headline"]
    assert len(a_json["simple_summary"]["crop_summaries"]) == 2

    # Verify seeded farmer 6 (2 historical observations) has no Unavailable history scores
    f6 = client.get("/api/farmers/6/analysis").json()
    for c in f6["crops"]:
        for h in c["history"]:
            assert h["stress_display"] is not None
            assert h["predicted_stress_index"] is not None
            assert h["irrigation_priority_score"] is not None

    # Verify 24h rain forecast postponement & water savings impact
    f6_rain = client.get("/api/farmers/6/analysis?rain_override_mm=15").json()
    assert f6_rain["rainfall_forecast"]["postpone_irrigation"] is True
    assert f6_rain["crops"][0]["water_recommendation"]["rain_adjusted"] is True
    assert f6_rain["crops"][0]["water_recommendation"]["rain_saved_m3"] > 0


def test_crud_edit_delete_duplicate_and_validation_edge_cases(client):
    # Invalid area (0) & invalid soil moisture (> 1) rejected with 422
    bad_payload = {
        "farmer_name": "Edge Test",
        "phone": "9999988888",
        "village_id": 1,
        "field_name": "Edge Plot",
        "area_acres": 0,
        "crop_type": "Cotton",
        "soil_type": "Black",
        "irrigation_method": "Drip",
        "growth_stage": "Flowering",
        "soil_moisture_m3_m3": 1.5,
        "soil_temperature_c": 28.0,
        "air_temperature_c": 32.0,
        "relative_humidity_pct": 55.0,
        "rainfall_mm_day": 0.0,
        "et0_mm_day": 5.0,
        "actual_et_mm_day": 3.0,
        "ndvi": 0.6,
        "soil_ph": 7.0,
        "soil_organic_carbon_pct": 0.6,
        "nitrogen_kg_ha": 200.0,
        "phosphorus_kg_ha": 25.0,
        "potassium_kg_ha": 240.0,
        "electrical_conductivity_ds_m": 0.7,
        "irrigated_in_last_7_days": False,
    }
    assert client.post("/api/farmers/register", json=bad_payload).status_code == 422

    # Valid registration
    good_payload = {**bad_payload, "area_acres": 2.5, "soil_moisture_m3_m3": 0.14}
    reg = client.post("/api/farmers/register", json=good_payload)
    assert reg.status_code == 200
    fid = reg.json()["farmer_id"]
    flid = reg.json()["field_id"]

    # Duplicate farmer (same phone + village) returns 409 Conflict
    dup = client.post("/api/farmers/register", json=good_payload)
    assert dup.status_code == 409

    # Edit farmer
    up_f = client.put(f"/api/farmers/{fid}", json={"farmer_name": "Edge Test Updated", "phone": "9999977777"})
    assert up_f.status_code == 200

    # Edit field growth stage
    up_fl = client.put(f"/api/fields/{flid}", json={"growth_stage": "Maturity"})
    assert up_fl.status_code == 200

    # Check data_quality & Maturity Cotton water tapering (FLD-018 = farmer 12)
    f12 = client.get("/api/farmers/12/analysis").json()
    cotton_maturity = next(c for c in f12["crops"] if c["field_code"] == "FLD-018")
    assert cotton_maturity["water_recommendation"]["water_m3"] == 0.0
    assert "data_quality" in cotton_maturity
    assert cotton_maturity["data_quality"]["soil_profile_provisional"] is True

    # Delete field & farmer
    assert client.delete(f"/api/fields/{flid}").status_code == 200
    assert client.delete(f"/api/farmers/{fid}").status_code == 200
    assert client.get(f"/api/farmers/{fid}/analysis").status_code == 404


def test_observation_update_and_irrigation_decision_log(client):
    # Record a fresh observation on field 1
    obs_payload = {
        "soil_moisture_m3_m3": 0.230,
        "soil_temperature_c": 26.0,
        "air_temperature_c": 31.0,
        "relative_humidity_pct": 65.0,
        "rainfall_mm_day": 6.5,
        "et0_mm_day": 4.5,
        "actual_et_mm_day": 4.1,
        "ndvi": 0.74,
        "soil_ph": 7.0,
        "soil_organic_carbon_pct": 0.70,
        "nitrogen_kg_ha": 210.0,
        "phosphorus_kg_ha": 28.0,
        "potassium_kg_ha": 260.0,
        "electrical_conductivity_ds_m": 0.65,
        "irrigated_in_last_7_days": True,
    }
    obs_res = client.post("/api/fields/1/observations", json=obs_payload)
    assert obs_res.status_code == 200
    assert obs_res.json()["status"] == "success"

    # Log a Farmer-in-the-Loop irrigation decision
    dec_res = client.post(
        "/api/fields/1/decisions",
        json={
            "decision_status": "Modified",
            "recommended_water_m3": 140.0,
            "applied_water_m3": 110.0,
            "officer_notes": "Applied 110 m3 via alternate furrow",
        },
    )
    assert dec_res.status_code == 200
    assert dec_res.json()["decision_status"] == "Modified"

    list_res = client.get("/api/fields/1/decisions")
    assert list_res.status_code == 200
    decs = list_res.json()["decisions"]
    assert len(decs) >= 1
    assert decs[0]["applied_water_m3"] == 110.0


def test_report_exports_pdf_and_excel(client):
    pdf = client.get("/api/reports/export?report_type=village&export_format=pdf")
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content[:4] == b"%PDF"

    xlsx = client.get("/api/reports/export?report_type=crop&export_format=excel")
    assert xlsx.status_code == 200
    assert "spreadsheetml" in xlsx.headers["content-type"]
    assert len(xlsx.content) > 500
