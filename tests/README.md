# Aanchal Test Suites Organization

* **`tests/`** *(Root)*: Cross-portal integration tests verifying all 6 original HTML portals under `frontend/`, relative navigation/assets, absence of duplicate generated frontend files, and ASGI backend connectivity (`pytest tests`).
* **`backend/tests/`**: Core FastAPI API, RBAC, database normalization, adapters, and offline sync tests (`pytest backend/tests`).
* **`ai_engine/tests/`**: Clinical risk scoring, multilingual assistant, and referral brief tests (`pytest ai_engine/tests`).
* **`maternal-child-healthcare/tests/`**: Isolated Auth & Notifications tests (`pytest maternal-child-healthcare/tests`).
* **`maps/tests/`**: Standalone React-Leaflet, geolocation, OSRM routing, facility filters, and offline caching tests (`npm --prefix maps test`).

Run all test suites via:
```bash
./scripts/run_tests.sh
```
