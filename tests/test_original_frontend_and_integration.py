"""Cross-portal structure, navigation, asset, and backend integration tests."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import re

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"

ORIGINAL_PORTALS = [
    "aanchal_landing_role_portal",
    "asha_worker",
    "booking",
    "hospital_operation_portal",
    "mother",
    "phc_doctor",
]


def test_all_six_original_frontend_folders_and_assets_present():
    for folder in ORIGINAL_PORTALS:
        html_file = FRONTEND / folder / "code.html"
        assert html_file.is_file(), f"Missing original portal: {html_file}"

    assert (FRONTEND / "aanchal_landing_role_portal" / "images" / "image_1.png").is_file()
    assert (FRONTEND / "shared" / "aanchal-bridge.js").is_file()
    assert (FRONTEND / "shared" / "tailwind.css").is_file()
    assert (FRONTEND / "favicon.ico").is_file()
    assert (FRONTEND / "favicon.svg").is_file()


def test_no_generated_duplicate_react_portal_in_frontend():
    for removed in ["src", "prototypes", "index.html", "App.tsx"]:
        assert not (FRONTEND / removed).exists(), f"Unexpected duplicate frontend item: frontend/{removed}"
    for legacy_root_dir in ORIGINAL_PORTALS + ["code.html", "index.html"]:
        assert not (ROOT / legacy_root_dir).exists(), f"Stray root duplicate remains: {legacy_root_dir}"


def test_original_portal_links_and_scripts_resolve_on_disk():
    stale_targets = [
        "../landing/Landing.html",
        "../mother-dashboard/MotherDashboard.html",
        "../asha-dashboard/AshaDashboard.html",
        "../doctor-dashboard/DoctorDashboard.html",
        "../nearby-care-map/NearbyCareMap.html",
        "../hospital-portal/HospitalPortal.html",
    ]
    for folder in ORIGINAL_PORTALS:
        html_path = FRONTEND / folder / "code.html"
        text = html_path.read_text(encoding="utf-8")

        for broken in stale_targets:
            assert broken not in text, f"Unresolved placeholder link {broken} in {folder}/code.html"

        assert "../shared/aanchal-bridge.js" in text
        assert "../shared/tailwind.css" in text
        assert "cdn.tailwindcss.com" not in text, f"Tailwind CDN must be removed from {folder}/code.html"
        assert "../favicon.ico" in text

        # Verify every relative href/src pointing to local files resolves inside frontend/
        for attr_val in re.findall(r'(?:href|src)="([^"]+)"', text):
            if attr_val.startswith(("http://", "https://", "#", "tel:")):
                continue
            resolved = (html_path.parent / attr_val).resolve()
            assert resolved.exists(), f"Broken local asset/link {attr_val} in {folder}/code.html -> {resolved}"


def test_vercel_asgi_backend_endpoints_return_200():
    spec = importlib.util.spec_from_file_location("vercel_backend_integration", ROOT / "api" / "index.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    client = TestClient(mod.app)
    for ep in ["/api/health", "/api/ai/languages", "/api/facilities?lat=26.8467&lng=80.9462", "/api/hospitals", "/api/beds"]:
        res = client.get(ep)
        assert res.status_code == 200, f"{ep} returned {res.status_code}: {res.text}"


def test_booking_page_has_inline_leaflet_osm_map_and_no_external_map_button():
    booking_html = (FRONTEND / "booking" / "code.html").read_text(encoding="utf-8")
    bridge_js = (FRONTEND / "shared" / "aanchal-bridge.js").read_text(encoding="utf-8")

    # No separate-map button, no radar SVG, no fabricated clinics
    assert "Open Interactive Leaflet Map" not in booking_html
    assert "data-maps-link" not in booking_html
    assert "Rampur Catchment Radar Map" not in booking_html
    assert "<svg viewBox=\"0 0 600 360\"" not in booking_html
    assert "const facilities = {" not in booking_html

    # Always-visible Leaflet container and local Leaflet assets
    assert 'id="bookingMap"' in booking_html
    assert 'id="bookingLocateBtn"' in booking_html
    assert "../shared/leaflet/leaflet.css" in booking_html
    assert "../shared/leaflet/leaflet.js" in booking_html
    assert (FRONTEND / "shared" / "leaflet" / "leaflet.css").is_file()
    assert (FRONTEND / "shared" / "leaflet" / "leaflet.js").is_file()

    # Standard OSM tile URL + real backend facilities/bookings wiring
    assert "https://tile.openstreetmap.org/{z}/{x}/{y}.png" in bridge_js
    assert "/api/facilities" in bridge_js
    assert "/api/bookings" in bridge_js
