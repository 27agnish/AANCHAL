# Aanchal Architecture Overview

```
frontend/ (:5173 Original HTML/Tailwind Portals + shared/aanchal-bridge.js)
  ├── aanchal_landing_role_portal/ (Landing & Role Selection + images/)
  ├── mother/, asha_worker/, phc_doctor/, booking/, hospital_operation_portal/
  └── calls Core Backend (:8020) over HTTP/JSON via aanchal-bridge.js

maps/ (:5174 Standalone React-Leaflet + OpenStreetMap + OSRM module)
  └── calls Core Backend (:8020) & public OSRM/OSM endpoints

backend/ (:8020 FastAPI + SQLAlchemy 2.0 + Pydantic v2)
  ├── ORM models in backend/app/models/ & Alembic migrations in database/migrations/
  ├── delegates clinical risk/assistant/handoff calls to ai_engine/ (:8000)
  └── integrates auth & delivery forwarding with maternal-child-healthcare/ (:8010)
```
