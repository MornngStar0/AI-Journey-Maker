# Environment Setup Guide — AI Journey Maker

## 1. Prerequisites

- **Docker & Docker Compose** (recommended for full stack: Postgres 16, Redis 7, MinIO, API, Worker, Web)
- **Local Development without Docker:**
  - Python 3.12+
  - Node.js 20+ / 22+ LTS & npm
  - Optional for live media/OCR: `ffmpeg`, `tesseract-ocr`, Playwright Chromium (`playwright install chromium`)

## 2. Quick Start (Docker Compose)

```bash
cp .env.example .env
# Edit .env and set secure JWT_SECRET_KEY and STORAGE credentials
docker compose up --build
```

Services:
- Web UI: `http://localhost:3000`
- FastAPI + Swagger: `http://localhost:8000/docs`
- MinIO Console: `http://localhost:9001`

## 3. Local Native Setup (API + Worker + Web)

```bash
# Backend API
cd services/api
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# Frontend Web
cd apps/web
npm install
npm run dev
```

## 4. Browser Extension Setup

```bash
cd apps/browser-extension
npm install
npm run build
```
Load `apps/browser-extension/dist` via `chrome://extensions` -> Enable Developer Mode -> **Load unpacked**.
