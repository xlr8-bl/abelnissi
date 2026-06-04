# AgriMarket Prediction System

A product-recommendation feature for an agricultural marketplace, built as a
**Software Construction** course project. It is split cleanly into a deployable
**backend** (recommendation API) and **frontend** (web UI), and demonstrates the
five **Software Construction Fundamentals** of SWEBOK Figure 1.1.

```
agrimarket-predition-system/
├── backend/          # Flask recommendation API  → deploy to Railway
│   ├── app.py                # HTTP routes
│   ├── recommender_service.py# model + catalogue + cache (core logic)
│   ├── data/                 # products.json, idx_to_product.json
│   ├── models/               # trained matrix-factorisation factors (.npy)
│   ├── tests/                # 30 pytest tests (unit + API)
│   ├── requirements.txt
│   ├── Procfile / railway.json / runtime.txt   # Railway config
│   └── .env.example
│
├── frontend/         # Static web app (HTML/CSS/JS) → deploy to Vercel
│   ├── index.html
│   ├── styles.css            # "Organic Biophilic" design system
│   ├── app.js                # calls the backend API
│   └── vercel.json
│
└── koms project/     # Original phased coursework (kept for reference)
    ├── phase1_tracking   phase2_model   phase3_api
    └── phase4_widget     phase5_cicd
```

> The deployable app is **`backend/`** (distilled from `phase3_api`) plus the new
> **`frontend/`**. The `koms project/` phases are preserved as the project's
> development history (tracking API, model training, CI/CD pipeline, etc.).

---

## How this maps to Figure 1.1 — Software Construction Fundamentals

| Fundamental | Where it shows up in this codebase |
|---|---|
| **1.1 Minimizing Complexity** | One clear responsibility per module: `app.py` only does HTTP, `recommender_service.py` holds the scoring/catalogue/cache logic. The frontend is dependency-free vanilla JS — no framework, no build step. |
| **1.2 Anticipating Change** | Everything that varies between environments is configuration, not code: `ALLOWED_ORIGINS`, `MODELS_DIR`, `DATA_DIR`, `PORT` (backend) and the `api-base-url` meta tag / `?api=` param (frontend). The model loader auto-detects a TFLite **or** numpy model so the model can change without touching the API. |
| **1.3 Constructing for Verification** | Small, testable units (`TTLCache`, `ProductCatalogue`, `RecommenderService`) with a `/health` endpoint and 30 automated tests. A bug found during construction (UTF-8 product names mangled on Windows) was fixed by reading JSON with explicit `encoding="utf-8"`. |
| **1.4 Reuse** | The frontend reuses the exact session + feedback contract from the Phase 4 widget. The backend reuses the Phase 2 model artifacts as-is. |
| **1.5 Standards in Construction** | REST/JSON conventions, semantic HTTP status codes, WCAG-AA accessible UI, a 4/8px spacing system, semantic design tokens, and `requirements.txt`-pinned dependencies. |

---

## Run locally

### Backend (Flask API — port 5002)
```bash
cd backend
pip install -r requirements.txt
python app.py            # serves http://localhost:5002
```

### Backend tests
```bash
cd backend
pip install -r requirements.txt
pytest                   # 30 tests, all should pass
```

### Frontend
The frontend is plain static files. The simplest way to view it:
```bash
cd frontend
python -m http.server 5173
# open http://localhost:5173  (it talks to http://localhost:5002 by default)
```
To point the UI at a different backend without editing code, either:
- edit the `<meta name="api-base-url">` tag in `index.html`, or
- open `index.html?api=https://your-backend.up.railway.app`.

---

## Deployment

The project is designed for a **split deployment**: backend on **Railway**,
frontend on **Vercel**.

### Step A — Deploy the backend to Railway

1. Push this repo to GitHub (if it isn't already).
2. Go to **railway.app** → **New Project** → **Deploy from GitHub repo** → pick this repo.
3. In the service **Settings → Root Directory**, set it to **`backend`**.
   (Railway then reads `backend/requirements.txt`, `Procfile`, and `railway.json`.)
4. Railway auto-detects Python, installs deps, and starts:
   `gunicorn app:app --bind 0.0.0.0:$PORT`. No start command needed — it's in the Procfile.
5. Under **Variables**, add:
   - `ALLOWED_ORIGINS` = `*` for now (you'll tighten it in Step C).
6. Deploy. Once live, open the generated URL (e.g. `https://agrimarket-api.up.railway.app`)
   and confirm `/health` returns `{"status":"ok", ...}`.
7. **Copy that URL** — you need it for the frontend.

### Step B — Deploy the frontend to Vercel

1. Go to **vercel.com** → **Add New… → Project** → import the same GitHub repo.
2. Set **Root Directory** to **`frontend`**.
3. Framework Preset: **Other** (it's static — no build command, output dir is `frontend` itself).
4. Before (or right after) deploying, point the UI at your Railway backend:
   open `frontend/index.html` and set the meta tag to your Railway URL:
   ```html
   <meta name="api-base-url" content="https://agrimarket-api.up.railway.app" />
   ```
   Commit and push — Vercel redeploys automatically.
5. Deploy. Vercel gives you a URL like `https://agrimarket.vercel.app`.

### Step C — Connect the two (CORS)

1. Back in **Railway → Variables**, set:
   - `ALLOWED_ORIGINS` = `https://agrimarket.vercel.app`  *(your exact Vercel URL)*
2. Railway redeploys. The frontend can now call the backend, and other origins are blocked.

Done — visit your Vercel URL and the recommendations load from Railway. ✅

---

## DevOps tooling

| Tool | File(s) | Status |
|---|---|---|
| **CI (GitHub Actions)** | `.github/workflows/ci.yml` | **Active.** On every push it runs the 30 backend tests, then builds the Docker image and smoke-tests `/health`. Runs entirely on GitHub's runners. |
| **Docker (backend)** | `backend/Dockerfile` | Builds a self-contained gunicorn image (non-root user, healthcheck). |
| **Docker Compose (full stack)** | `docker-compose.yml` (root) | `docker compose up --build` → API on :5002, frontend on :8080. No database required. |
| **Railway / Vercel** | `backend/Procfile`, `railway.json`, `runtime.txt`; `frontend/vercel.json` | Hosting config — see Deployment above. |
| **Jenkins + Nginx (reference)** | `koms project/phase5_cicd/` | The original production-server pipeline (rolling deploy, Docker Hub, MySQL tracker). Names are consistent (`api`/`tracker`, `agrimarket-*` images) but it requires a Jenkins server + credentials to run; GitHub Actions is the active CI in its place. |

Run the full stack locally with Docker:
```bash
docker compose up --build      # http://localhost:8080
```

## API reference

| Method | Endpoint | Purpose |
|---|---|---|
| `GET`  | `/` | Service info / endpoint list |
| `GET`  | `/health` | Health check (used by Railway) |
| `GET`  | `/api/v1/recommendations?session_id=&viewed=&top_k=` | Personalised recommendations |
| `GET`  | `/api/v1/recommendations/popular?top_k=` | Popular-items fallback |
| `POST` | `/api/v1/recommendations/feedback` | Record thumbs up/down |

Author: AJEICHEK ABEL NISSI (CT23A010)
