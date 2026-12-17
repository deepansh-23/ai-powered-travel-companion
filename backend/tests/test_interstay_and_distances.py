"""Automated tests for inter-stay transfer PDF rendering and Step 1 scope distances / travel range."""

from fastapi.testclient import TestClient

from app.main import app
from app.services.pdf_service import pdf_service
from app.services.scope_service import NEARBY_THRESHOLD_KM, build_scope, enrich_scope_distances

client = TestClient(app)


# ------------------------------------------------------------------ Part 2: Scope distances & travel range
def test_enrich_scope_distances_haversine_accuracy_and_landing_zero():
    items = [
        {"name": "Tokyo", "note": "Capital", "lat": 35.6762, "lng": 139.6503},
        {"name": "Hakone", "note": "Hot springs", "lat": 35.2324, "lng": 139.1069},
        {"name": "Kyoto", "note": "Temples", "lat": 35.0116, "lng": 135.7681},
        {"name": "Hiroshima", "note": "Peace Park", "lat": 34.3853, "lng": 132.4553},
        {"name": "Mystery Island", "note": "No coordinates"},
    ]
    enriched = enrich_scope_distances(items, landing_place="Tokyo", threshold_km=NEARBY_THRESHOLD_KM)
    by_name = {it["name"]: it for it in enriched}

    assert by_name["Tokyo"]["distance_km"] == 0.0
    assert by_name["Tokyo"]["proximity"] == "start"

    # Tokyo -> Hakone is ~70 km (nearby)
    assert 55.0 <= by_name["Hakone"]["distance_km"] <= 90.0
    assert by_name["Hakone"]["proximity"] == "nearby"

    # Tokyo -> Kyoto is ~369 km (nearby under 400 km threshold)
    assert 350.0 <= by_name["Kyoto"]["distance_km"] <= 390.0
    assert by_name["Kyoto"]["proximity"] == "nearby"

    # Tokyo -> Hiroshima is ~675 km (farther)
    assert 650.0 <= by_name["Hiroshima"]["distance_km"] <= 710.0
    assert by_name["Hiroshima"]["proximity"] == "farther"

    # Missing coordinates are handled gracefully without crashing
    assert by_name["Mystery Island"]["distance_km"] is None
    assert by_name["Mystery Island"]["proximity"] is None


def test_enrich_scope_distances_nearby_farther_and_fallback():
    items = [
        {"name": "Hakone", "lat": 35.2324, "lng": 139.1069},
        {"name": "Kyoto", "lat": 35.0116, "lng": 135.7681},
        {"name": "Hiroshima", "lat": 34.3853, "lng": 132.4553},
    ]

    nearby = enrich_scope_distances(items, landing_place="Tokyo", threshold_km=400.0, travel_range="nearby")
    assert [it["name"] for it in nearby] == ["Hakone", "Kyoto"]

    farther = enrich_scope_distances(items, landing_place="Tokyo", threshold_km=400.0, travel_range="farther")
    assert [it["name"] for it in farther] == ["Hiroshima"]

    all_items = enrich_scope_distances(items, landing_place="Tokyo", threshold_km=400.0, travel_range="all")
    assert len(all_items) == 3

    # Fallback: when threshold is too small for any match, return closest options instead of empty list
    fallback_nearby = enrich_scope_distances(items, landing_place="Tokyo", threshold_km=5.0, travel_range="nearby")
    assert len(fallback_nearby) == 3
    assert fallback_nearby[0]["name"] == "Hakone"


def test_scope_endpoint_backward_compatible_and_supports_landing_and_range():
    # Omitting landing_place and travel_range must still work identically
    res_legacy = client.post("/api/itinerary/scope", json={"destination": "Japan", "duration_days": 8})
    assert res_legacy.status_code == 200
    body = res_legacy.json()
    assert body["kind"] == "country"
    assert body["default_arrival"] == "Tokyo"
    assert body["landing_place"] == "Tokyo"
    assert body["nearby_threshold_km"] == NEARBY_THRESHOLD_KM
    assert len(body["suggestions"]) >= 1
    assert any(s.get("distance_km") is not None for s in body["suggestions"])

    # Explicit landing_place = Osaka recalculates distances relative to Osaka
    res_osaka = client.post(
        "/api/itinerary/scope",
        json={"destination": "Japan", "duration_days": 8, "landing_place": "Osaka", "travel_range": "nearby"},
    )
    assert res_osaka.status_code == 200
    osaka_body = res_osaka.json()
    assert osaka_body["landing_place"] == "Osaka"
    assert osaka_body["travel_range"] == "nearby"
    kyoto = next((s for s in osaka_body["suggestions"] if s["name"] == "Kyoto"), None)
    assert kyoto is not None
    assert kyoto["distance_km"] is not None and kyoto["distance_km"] < 80.0
    assert kyoto["proximity"] == "nearby"


def test_build_scope_static_state_includes_coords_and_distances():
    from app.utils.scope_defaults import STATES

    static_ai = STATES["rajasthan"]
    scope = build_scope("state", "Rajasthan", 7, static_ai, source="static", landing_place="Jaipur")
    assert scope.kind == "state"
    assert scope.landing_place == "Jaipur"
    udaipur = next((s for s in scope.suggestions if s["name"] == "Udaipur"), None)
    assert udaipur is not None
    assert udaipur["distance_km"] is not None and 300.0 <= udaipur["distance_km"] <= 400.0


# ------------------------------------------------------------------ Part 1: PDF Inter-stay transfer rendering
def test_pdf_export_interstay_flight_shows_flight_and_never_cab(monkeypatch):
    import app.services.pdf_service as pdf_mod

    captured_texts = []
    orig_paragraph = pdf_mod.Paragraph

    def spy_paragraph(text, *args, **kwargs):
        captured_texts.append(str(text))
        return orig_paragraph(text, *args, **kwargs)

    monkeypatch.setattr(pdf_mod, "Paragraph", spy_paragraph)

    payload = {
        "title": "Japan Multi-City Trip",
        "destination": "Japan",
        "source": "Delhi",
        "duration_days": 5,
        "selected_hotels": [
            {"name": "Park Hyatt Tokyo", "area": "Tokyo", "nightly_price": 18000, "rating": 4.8},
            {"name": "The Ritz-Carlton Kyoto", "area": "Kyoto", "nightly_price": 16000, "rating": 4.9},
        ],
        "transfers": [
            {
                "from_stay": 0,
                "to_stay": 1,
                "from_area": "Tokyo",
                "to_area": "Kyoto",
                "distance_km": 370,
                "choice": {
                    "mode": "flight",
                    "operator": "ANA",
                    "number": "NH 85",
                    "departure_time": "2099-05-12 09:00",
                    "arrival_time": "2099-05-12 10:15",
                    "duration_formatted": "1h 15m",
                    "price": 9800,
                },
            }
        ],
        "days": [],
        "estimated_budget_total": "₹1,25,000 total estimate",
    }

    pdf_bytes = pdf_service.generate_itinerary_pdf_bytes("Japan Multi-City Trip", payload)
    assert pdf_bytes.startswith(b"%PDF-")
    joined = "\n".join(captured_texts)
    assert "Inter-Stay Transfers" in joined
    assert "Tokyo → Kyoto (Flight):" in joined
    assert "ANA NH 85" in joined
    assert "09:00" in joined and "10:15" in joined
    assert "by cab" not in joined.lower()


def test_pdf_export_interstay_cab_fallback_when_no_flight_or_train(monkeypatch):
    import app.services.pdf_service as pdf_mod

    captured_texts = []
    orig_paragraph = pdf_mod.Paragraph

    def spy_paragraph(text, *args, **kwargs):
        captured_texts.append(str(text))
        return orig_paragraph(text, *args, **kwargs)

    monkeypatch.setattr(pdf_mod, "Paragraph", spy_paragraph)

    payload = {
        "title": "Jaipur to Agra Trip",
        "destination": "Rajasthan",
        "source": "Delhi",
        "duration_days": 4,
        "selected_hotels": [
            {"name": "Pink Inn", "area": "Jaipur", "nightly_price": 4000},
            {"name": "Taj View", "area": "Agra", "nightly_price": 4500},
        ],
        "transfers": [
            {
                "from_stay": 0,
                "to_stay": 1,
                "from_area": "Jaipur",
                "to_area": "Agra",
                "distance_km": 240,
                "hours": 4.5,
                "choice": {"mode": "cab"},
            }
        ],
        "days": [],
    }

    pdf_bytes = pdf_service.generate_itinerary_pdf_bytes("Jaipur to Agra Trip", payload)
    assert pdf_bytes.startswith(b"%PDF-")
    joined = "\n".join(captured_texts)
    assert "Inter-Stay Transfers" in joined
    assert "by cab (estimate)" in joined.lower()
