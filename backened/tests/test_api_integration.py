"""Comprehensive backend, authentication, authorization, and API integration tests."""

from datetime import datetime, timedelta, timezone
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


def _login_headers(client: TestClient, username: str, password: str) -> dict:
    res = client.post("/api/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_metadata_and_ui_serving(client):
    health = client.get("/health")
    assert health.status_code == 200
    h_json = health.json()
    assert h_json["status"] == "healthy"
    assert h_json["db_backend"] == "sqlite"
    assert h_json["model_loaded"] is True

    # Protected metadata requires auth
    assert client.get("/metadata").status_code == 401
    headers = _login_headers(client, "vo_aloor", "Village@123")
    meta = client.get("/metadata", headers=headers)
    assert meta.status_code == 200
    assert "feature_columns" in meta.json()

    ui = client.get("/ui/")
    assert ui.status_code == 200
    assert "GramDrishti AI" in ui.text
    assert "page-login" in ui.text


def test_role_based_auth_and_jurisdiction_restrictions(client):
    # 1. Direct API access without auth -> 401
    assert client.get("/api/dashboard").status_code == 401
    assert client.get("/api/farmers/1/analysis").status_code == 401
    assert client.get("/api/reports/export").status_code == 401

    # 2. Invalid username & invalid password -> 401
    assert client.post("/api/auth/login", json={"username": "no_such_user", "password": "x"}).status_code == 401
    assert client.post("/api/auth/login", json={"username": "vo_aloor", "password": "wrong"}).status_code == 401

    # 3. Inactive account -> 403
    assert client.post("/api/auth/login", json={"username": "vo_inactive", "password": "Village@123"}).status_code == 403

    # 4. Valid Village Officer login (Aloor, village_id=1, mandal_id=1)
    vo_res = client.post("/api/auth/login", json={"username": "vo_aloor", "password": "Village@123"})
    assert vo_res.status_code == 200
    vo_data = vo_res.json()
    assert vo_data["officer"]["role"] == "village_officer"
    assert vo_data["officer"]["assigned_village_id"] == 1
    vo_headers = {"Authorization": f"Bearer {vo_data['access_token']}"}

    # Verify /api/auth/me and scoped dashboard
    me = client.get("/api/auth/me", headers=vo_headers)
    assert me.status_code == 200
    assert me.json()["officer"]["username"] == "vo_aloor"

    vo_dash = client.get("/api/dashboard", headers=vo_headers).json()
    assert all(f["village_id"] == 1 for f in vo_dash["farmer_directory"])

    # Village Officer cannot access another village or another village's farmer
    assert client.get("/api/dashboard?village_id=2", headers=vo_headers).status_code == 403
    assert client.get("/api/farmers/4/analysis", headers=vo_headers).status_code == 403
    assert client.get("/api/fields/6/detail", headers=vo_headers).status_code == 403

    # 5. Valid Mandal Officer login (Chevella, mandal_id=1)
    mo_res = client.post("/api/auth/login", json={"username": "mo_chevella", "password": "Mandal@123"})
    assert mo_res.status_code == 200
    mo_data = mo_res.json()
    assert mo_data["officer"]["role"] == "mandal_officer"
    assert mo_data["officer"]["assigned_mandal_id"] == 1
    mo_headers = {"Authorization": f"Bearer {mo_data['access_token']}"}

    mo_dash = client.get("/api/dashboard", headers=mo_headers).json()
    assert all(f["mandal_id"] == 1 for f in mo_dash["farmer_directory"])

    # Mandal Officer cannot access another mandal or farmer outside their mandal
    assert client.get("/api/dashboard?mandal_id=4", headers=mo_headers).status_code == 403
    assert client.get("/api/farmers/8/analysis", headers=mo_headers).status_code == 403

    # 6. Expired token rejected -> 401
    import auth_service
    expired_tok = auth_service.create_access_token({
        "jti": "expired_jti",
        "user_id": vo_data["officer"]["user_id"],
        "username": "vo_aloor",
        "role": "village_officer",
        "exp": int((datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp()),
    })
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired_tok}"}).status_code == 401

    # 7. Logout revokes session server-side -> subsequent calls return 401
    assert client.post("/api/auth/logout", headers=vo_headers).status_code == 200
    assert client.get("/api/auth/me", headers=vo_headers).status_code == 401
    assert client.get("/api/dashboard", headers=vo_headers).status_code == 401


def test_dashboard_and_fao56_water_balance(client):
    headers = _login_headers(client, "mo_chevella", "Mandal@123")
    filters = client.get("/api/filters", headers=headers)
    assert filters.status_code == 200
    f_json = filters.json()
    assert len(f_json["mandals"]) == 1
    assert f_json["mandals"][0]["mandal_id"] == 1

    dash = client.get("/api/dashboard", headers=headers)
    assert dash.status_code == 200
    d_json = dash.json()
    assert d_json["summary"]["total_farmers"] == 3
    first_field = d_json["field_records"][0]
    assert "water_balance" in first_field
    wb = first_field["water_balance"]
    assert 0.0 <= wb["ks_coefficient"] <= 1.0
    assert wb["vpd_kpa"] >= 0.0
    assert wb["taw_mm"] > 0.0


def test_farmer_registration_multi_crop_and_persistence(client):
    headers = _login_headers(client, "vo_aloor", "Village@123")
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
    # Village Officer cannot register in another village
    assert client.post("/api/farmers/register", json={**payload, "village_id": 2}, headers=headers).status_code == 403

    reg = client.post("/api/farmers/register", json=payload, headers=headers)
    assert reg.status_code == 200
    r_json = reg.json()
    farmer_id = r_json["farmer_id"]
    field_id = r_json["field_id"]
    assert farmer_id > 12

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
    reg2 = client.post("/api/farmers/register", json=payload2, headers=headers)
    assert reg2.status_code == 200
    assert reg2.json()["farmer_id"] == farmer_id

    dash = client.get("/api/dashboard", headers=headers).json()
    assert any(f["farmer_id"] == farmer_id and f["farmer_name"] == "Test Farmer Kavitha" for f in dash["farmer_directory"])

    analysis = client.get(f"/api/farmers/{farmer_id}/analysis?field_id={field_id}", headers=headers)
    assert analysis.status_code == 200
    a_json = analysis.json()
    assert len(a_json["crops"]) == 2
    assert a_json["water_allocation"]["calculable"] is True
    assert abs(a_json["water_allocation"]["total_pct"] - 100.0) <= 0.2
    assert "simple_summary" in a_json
    assert a_json["irrigation_methods"][0]["tutorial"]["url"].startswith("https://www.youtube.com/")

    # Verify 24h rain forecast postponement & water savings impact
    f1_rain = client.get("/api/farmers/1/analysis?rain_override_mm=15", headers=headers).json()
    assert f1_rain["rainfall_forecast"]["postpone_irrigation"] is True
    assert f1_rain["crops"][0]["water_recommendation"]["rain_adjusted"] is True
    assert f1_rain["crops"][0]["water_recommendation"]["rain_saved_m3"] > 0


def test_crud_edit_delete_duplicate_and_validation_edge_cases(client):
    vo_headers = _login_headers(client, "vo_aloor", "Village@123")
    vo_kamb_headers = _login_headers(client, "vo_kambadur", "Village@123")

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
    assert client.post("/api/farmers/register", json=bad_payload, headers=vo_headers).status_code == 422

    good_payload = {**bad_payload, "area_acres": 2.5, "soil_moisture_m3_m3": 0.14}
    reg = client.post("/api/farmers/register", json=good_payload, headers=vo_headers)
    assert reg.status_code == 200
    fid = reg.json()["farmer_id"]
    flid = reg.json()["field_id"]

    # Duplicate farmer (same phone + village) returns 409 Conflict
    assert client.post("/api/farmers/register", json=good_payload, headers=vo_headers).status_code == 409

    # Edit farmer & field
    assert client.put(f"/api/farmers/{fid}", json={"farmer_name": "Edge Test Updated", "phone": "9999977777"}, headers=vo_headers).status_code == 200
    assert client.put(f"/api/fields/{flid}", json={"growth_stage": "Maturity"}, headers=vo_headers).status_code == 200

    # Check Maturity Cotton water tapering (FLD-018 = farmer 12 in Kambadur)
    f12 = client.get("/api/farmers/12/analysis", headers=vo_kamb_headers).json()
    cotton_maturity = next(c for c in f12["crops"] if c["field_code"] == "FLD-018")
    assert cotton_maturity["water_recommendation"]["water_m3"] == 0.0
    assert cotton_maturity["data_quality"]["soil_profile_provisional"] is True

    # Delete field & farmer
    assert client.delete(f"/api/fields/{flid}", headers=vo_headers).status_code == 200
    assert client.delete(f"/api/farmers/{fid}", headers=vo_headers).status_code == 200
    assert client.get(f"/api/farmers/{fid}/analysis", headers=vo_headers).status_code == 404


def test_observation_update_and_irrigation_decision_log(client):
    headers = _login_headers(client, "vo_aloor", "Village@123")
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
    obs_res = client.post("/api/fields/1/observations", json=obs_payload, headers=headers)
    assert obs_res.status_code == 200

    dec_res = client.post(
        "/api/fields/1/decisions",
        json={
            "decision_status": "Modified",
            "recommended_water_m3": 140.0,
            "applied_water_m3": 110.0,
            "officer_notes": "Applied 110 m3 via alternate furrow",
            "follow_up_date": "2026-12-02",
        },
        headers=headers,
    )
    assert dec_res.status_code == 200
    assert dec_res.json()["follow_up_date"] == "2026-12-02"

    list_res = client.get("/api/fields/1/decisions", headers=headers)
    assert list_res.status_code == 200
    assert list_res.json()["decisions"][0]["applied_water_m3"] == 110.0
    assert list_res.json()["decisions"][0]["follow_up_date"] == "2026-12-02"

    # Mandal Officer can monitor Village Officer field actions in their mandal
    mo_headers = _login_headers(client, "mo_chevella", "Mandal@123")
    mo_dash = client.get("/api/dashboard", headers=mo_headers).json()
    assert len(mo_dash["recent_officer_actions"]) >= 1
    assert mo_dash["recent_officer_actions"][0]["follow_up_date"] == "2026-12-02"


def test_report_exports_pdf_and_excel(client):
    headers = _login_headers(client, "vo_aloor", "Village@123")
    pdf = client.get("/api/reports/export?report_type=village&export_format=pdf", headers=headers)
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content[:4] == b"%PDF"

    xlsx = client.get("/api/reports/export?report_type=crop&export_format=excel", headers=headers)
    assert xlsx.status_code == 200
    assert "spreadsheetml" in xlsx.headers["content-type"]
    assert len(xlsx.content) > 500
