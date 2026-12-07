# 12. Deployment Architecture

## 1. Repository & Render Configuration
- **GitHub Repository**: `https://github.com/abhhe/stresscrop` (`stresscrop` remote, `main` branch; `origin` points to `kirankumarperni20-bit/crop-stress`).
- **Live Render URL**: `https://gramdrishti-ai.onrender.com/ui` (API Docs at `/docs`, health at `/health`).
- **Runtime & Build**:
  - Working/Root Directory: `backened/` (or root with `cd backened`).
  - Build Command: `pip install -r backened/requirements.txt` (includes pinned `scikit-learn==1.9.0` and `python-multipart` for Render compatibility).
  - Start Command: `uvicorn app:app --host 0.0.0.0 --port $PORT` (from `backened/`).
- **Frontend Serving**: FastAPI mounts `../frontend` at `/ui` via `StaticFiles(directory=FRONTEND_DIR, html=True)`, eliminating separate static-site hosting and CORS issues.

## 2. Production Deployment Diagram

```mermaid
flowchart TB
    DEV["Developer Push -> GitHub (abhhe/stresscrop main)"] -->|"Auto-Deploy Trigger"| R["Render Web Service (Python + Uvicorn)"]
    R -->|"Serves /ui StaticFiles"| BR["User Browser (https://gramdrishti-ai.onrender.com/ui)"]
    R -->|"Runs FastAPI + Random Forest (crop_stress_models.joblib)"| API["API Endpoints (/api/*)"]
    API -->|"Current Render State: Ephemeral SQLite"| SQ[("cropcare_local.db")]
    API -.->|"Optional External MySQL via Env Vars"| MY[("Managed MySQL")]
    API -->|"24h Forecast (HTTPS)"| OM["Open-Meteo / MET Norway"]
```

## 3. Local vs. Production Differences
| Aspect | Local Development | Production (Render) |
|---|---|---|
| **Database** | Local MySQL 8.0 (`cropcare_db`) via `backened/.env` | Falls back to ephemeral SQLite (`cropcare_local.db`) unless external MySQL env vars are provided |
| **Persistence** | Persistent across restarts | Ephemeral filesystem resets on Render redeploy/sleep in SQLite mode |
| **Secrets** | `backened/.env` (gitignored) | Render Dashboard Environment Variables (`AUTH_SECRET_KEY`, `DB_*`) |
| **Weather Egress** | Direct local network | Shared Render IP (falls back to `api.met.no` if Open-Meteo throttles) |
