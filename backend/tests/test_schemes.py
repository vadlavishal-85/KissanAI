"""Unit and API tests for KisanAI Government Schemes module."""

from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_list_schemes_returns_verified_central_and_telangana_catalog() -> None:
    response = client.get("/api/v1/schemes?language=en")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "success"
    data = body["data"]
    assert data["total_count"] >= 8
    levels = {s["government_level"] for s in data["schemes"]}
    assert levels == {"central", "telangana"}
    for scheme in data["schemes"]:
        assert scheme["official_url"].startswith("https://")
        assert scheme["last_verified_date"]
        assert scheme["verification_status"] == "verified_official_portal"
        # No invented deadlines on ongoing schemes.
        assert scheme["application_deadline"] is None


def test_filter_schemes_by_level_category_and_query() -> None:
    tg = client.get("/api/v1/schemes?level=telangana").json()["data"]
    assert tg["total_count"] >= 2
    assert all(s["government_level"] == "telangana" for s in tg["schemes"])
    tg_ids = {s["scheme_id"] for s in tg["schemes"]}
    assert "tg_rythu_bharosa" in tg_ids
    assert "tg_rythu_bima" in tg_ids

    ins = client.get("/api/v1/schemes?category=Crop+Insurance").json()["data"]
    assert ins["total_count"] >= 2
    assert all(s["category"] == "Crop Insurance" for s in ins["schemes"])

    q = client.get("/api/v1/schemes?q=PM-KISAN").json()["data"]
    assert q["total_count"] >= 1
    assert "pm_kisan" in {s["scheme_id"] for s in q["schemes"]}


def test_schemes_localization_preserves_official_name_and_adds_note() -> None:
    hi = client.get("/api/v1/schemes/pm_kisan?language=hi")
    assert hi.status_code == 200
    hi_data = hi.json()["data"]
    assert hi_data["official_name"] == "PM-KISAN (Pradhan Mantri Kisan Samman Nidhi)"
    assert hi_data["language"] == "hi"
    assert "₹6,000" in hi_data["main_benefit"]
    assert "आधिकारिक" in hi_data["translation_note"]

    te = client.get("/api/v1/schemes/tg_rythu_bharosa?language=te")
    assert te.status_code == 200
    te_data = te.json()["data"]
    assert te_data["language"] == "te"
    assert "తెలంగాణ" in te_data["short_description"]
    assert "అధికారిక" in te_data["translation_note"]


def test_scheme_detail_not_found() -> None:
    response = client.get("/api/v1/schemes/nonexistent_scheme_id")
    assert response.status_code == 404
