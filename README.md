## Antibody ML Inference System

End-to-end system for running monoclonal antibody viscosity and stability predictions using:
- **Backend**: FastAPI (Python) with integrated DeepViscosity and deepStabP calls
- **Frontend**: React + TypeScript (Vite) with Material UI
- **Models**: `DeepViscosity` and `deepStabP` cloned as git subfolders under `models/`
- **Infra**: Dockerized services, optional `docker-compose`, and GitHub Actions CI/CD

---

### Overview

- **FastAPI backend (`backend/`)**
  - Loads model metadata at startup and exposes:
    - `GET /health` – service + per-model status and uptime
    - `POST /predict/viscosity` – JSON body: `antibody_id`, `heavy_chain`, `light_chain`
    - `POST /predict/stability` – same schema
    - `POST /predict/batch?model_name=viscosity|stability` – CSV upload
  - Strict validation using Pydantic:
    - All fields required
    - Amino acid characters limited to `ACDEFGHIKLMNPQRSTVWY`
    - Batch size limited by `APP_MAX_BATCH_SIZE`
  - Logging via Loguru:
    - Requests, responses, latency, errors (with stack traces)
    - Logs in `backend/logs/app.log`
  - Model integration:
    - **DeepViscosity**: calls the official `deepviscosity_predictor.py` via subprocess inside `models/DeepViscosity`
    - **deepStabP**: calls an external deepStabP FastAPI (from the official repo) via HTTP

- **React frontend (`frontend/`)**
  - Manual form:
    - Fields: `antibody_id`, `heavy_chain`, `light_chain`
    - Model selection: `DeepViscosity` or `deepStabP`
    - Inline validation and clear error messages
    - Displays prediction result (class/badges or stability value) with latency and model version
  - CSV batch tab:
    - CSV upload with required header: `antibody_id,heavy_chain,light_chain`
    - Sample template download button
    - Results table (per-row outputs)
  - Configurable backend base URL via `VITE_API_BASE_URL`

---

### Local Development

#### Backend (FastAPI)

Requirements:
- Python 3.9+ (3.11 recommended for this project)

Setup:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

uvicorn uvicorn_app:app --reload --host 0.0.0.0 --port 8000
```

Open:
- Docs: `http://localhost:8000/docs`
- Health: `http://localhost:8000/health`

#### Frontend (React + Vite)

```bash
cd frontend
npm install
npm run dev -- --host 0.0.0.0 --port 5173
```

Open: `http://localhost:5173`

Ensure the backend is running at `http://localhost:8000` or set `VITE_API_BASE_URL` in a `.env` file in `frontend/`.

---

### Model Integration Details

#### DeepViscosity

- Repo cloned under `models/DeepViscosity`.
- Backend service: `app/services/deepviscosity_service.py`
- Workflow:
  1. Backend writes `DeepViscosity_input.csv` with columns `Name,Heavy_Chain,Light_Chain`.
  2. Calls `python deepviscosity_predictor.py` in that folder.
  3. Reads `DeepViscosity_classes.csv` and extracts:
     - `DeepViscosity_classes` (0 = LOW, 1 = HIGH)
     - `Prob_Mean` as score

#### deepStabP

- Repo cloned under `models/deepStabP`.
- Because the model is very large (~7GB), the recommended approach is:
  - Run the official deepStabP FastAPI (from its repo) as a separate container / service.
  - Configure backend to call it via HTTP using `DEEPSTABP_URL`.
- Backend service: `app/services/deepstabp_service.py`
  - Sends POST to `${DEEPSTABP_URL}/api/v1/predict` with the required JSON payload.
  - Expects a prediction in the response; maps it to a `stability_score`.

---

### API Usage Examples

#### Manual viscosity prediction

```bash
curl -X POST "http://localhost:8000/predict/viscosity" \
  -H "Content-Type: application/json" \
  -d '{
    "antibody_id": "AB123",
    "heavy_chain": "EVQLVESGGGLVQPGGSLRLS",
    "light_chain": "DIQMTQSPSSLSASVGDRVTIT"
  }'
```

#### Manual stability prediction

```bash
curl -X POST "http://localhost:8000/predict/stability" \
  -H "Content-Type: application/json" \
  -d '{
    "antibody_id": "AB123",
    "heavy_chain": "EVQLVESGGGLVQPGGSLRLS",
    "light_chain": "DIQMTQSPSSLSASVGDRVTIT"
  }'
```

#### Batch CSV prediction

CSV format:

```text
antibody_id,heavy_chain,light_chain
AB1,EVQLVESGGGLVQPGGSLRLS,DIQMTQSPSSLSASVGDRVTIT
AB2,EVQLVESGGGLVQPGGSLRLS,DIQMTQSPSSLSASVGDRVTIT
```

Request:

```bash
curl -X POST "http://localhost:8000/predict/batch?model_name=viscosity" \
  -H "Content-Type: multipart/form-data" \
  -F "file=@batch.csv"
```

---

### Docker Usage

#### Backend image

```bash
cd backend
docker build -t antibody-backend:latest .
docker run --rm -p 8000:8000 \
  -v $(pwd)/../models:/app/models:ro \
  --name antibody-backend \
  antibody-backend:latest
```

#### Frontend image

```bash
cd frontend
docker build -t antibody-frontend:latest .
docker run --rm -p 5173:80 \
  -e VITE_API_BASE_URL=http://localhost:8000 \
  --name antibody-frontend \
  antibody-frontend:latest
```

#### docker-compose (recommended for local dev)

From repo root:

```bash
docker compose up --build
```

Services:
- Frontend: `http://localhost:5173`
- Backend: `http://localhost:8000`

---


```bash
docker compose up -d --build
```

7. Configure security groups / firewall:
   - Expose port `5173` (frontend) and/or map to `80/443` behind a reverse proxy.
   - Optionally secure with HTTPS via nginx/Traefik + Let’s Encrypt.

---

### CI/CD Pipeline (GitHub Actions)

Workflow: `.github/workflows/ci-cd.yml`

- Triggers on:
  - `push` and `pull_request` to `main`/`master`.
- Steps:
  - **Backend job**
    - Install Python + backend dependencies.
    - Run a simple smoke test (`python -m compileall .`).
    - Build backend Docker image.
  - **Frontend job**
    - Install Node + frontend dependencies.
    - Run `npm run lint`.
    - Run `npm run build`.
  - **Publish images**
    - After both jobs pass on push:
      - Build and push backend and frontend images to GitHub Container Registry (`ghcr.io`).

Required secrets:
- `GITHUB_TOKEN` is provided by GitHub automatically for pushing packages.

---

### Logging

- Backend logs are structured JSON entries in `backend/logs/app.log`:
  - Request metadata (method, path, latency).
  - Model load events.
  - Prediction events (with sanitized metadata, not full sequences).
  - Full stack traces on errors.
- Docker volume `backend-logs` persists logs across container restarts.

---

**Working**

<img width="1245" height="638" alt="image" src="https://github.com/user-attachments/assets/b7bbeeb3-b02b-49fb-8ac1-90140fcbd589" />


