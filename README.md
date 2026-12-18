# WebScore AI

> **Analyze. Score. Improve.**

WebScore AI is a full-stack, AI-powered website analyzer SaaS web application built with **React + TypeScript + Tailwind CSS + Framer Motion + Recharts** on the frontend and **Python + FastAPI + Playwright + BeautifulSoup + axe-core + OpenAI + SQLAlchemy** on the backend.

## Key Features

- **Real-Time Multi-Step Scanner**: 10 live scanning stages streamed via WebSockets (with automatic polling fallback).
- **Playwright Multi-Viewport Capture**: Real screenshots and responsiveness checks at `1440px` (Desktop), `1280px` (Laptop), `768px` (Tablet), `390px` (Mobile), and `320px` (Small Mobile).
- **AI Vision UI/UX Analysis (OpenAI)**: Critiques desktop & mobile screenshots for visual hierarchy, color palette, typography, spacing, readability, and layout consistency. Clearly distinguishes visual observations from issues requiring interactive testing.
- **Performance & Core Web Vitals**: Integrates Google PageSpeed Insights (Lighthouse lab + CrUX real-user field data including INP when available), optional local Lighthouse CLI, and real Playwright Chromium Navigation Timing / PerformanceObserver lab measurements.
- **SEO Analyzer**: Checks meta title, description, heading structure, image `alt` tags, canonical URL, `robots.txt`, `sitemap.xml`, Open Graph tags, JSON-LD structured data, internal links, and sampled broken links.
- **axe-core Accessibility Audit**: Bundled locally (`axe-core 4.10.2`), reporting Critical, Serious, Moderate, and Minor violations. Explicitly notes that automated checks cannot guarantee full WCAG compliance.
- **Deterministic Weighted Scoring**:
  `Overall = (UI/UX × 0.25) + (Performance × 0.25) + (Responsiveness × 0.20) + (SEO × 0.15) + (Accessibility × 0.15)`
  Never invents a score for an unavailable category.
- **PDF Report Export**: Executive-ready downloadable PDF generated via ReportLab with embedded screenshots.
- **Security Hardening**: Strict URL validation, SSRF protection (blocks localhost, private RFC1918, link-local metadata IPs), redirect validation, Playwright route interception, rate limiting, concurrency limits, and isolated ephemeral browser contexts.

## Quick Start

### 1. Environment Variables

Copy `.env.example` to `.env` and configure any optional keys:

```bash
cp .env.example .env
```

- `OPENAI_API_KEY`: Required for AI Vision UI/UX scoring, AI website classification, and OpenAI-powered recommendations. When unset, heuristic classification, measured DOM design tokens, and rule-based recommendations from real scan findings are used — and AI Vision score is honestly marked `Unavailable`.
- `PAGESPEED_API_KEY`: Optional key for higher Google PageSpeed Insights API quota (CrUX field data & Lighthouse).
- `DATABASE_URL`: Optional PostgreSQL connection string (e.g., `postgresql://webscore:webscore@localhost:5432/webscore_ai`). Defaults automatically to local SQLite (`backend/webscore.db`).

### 2. Optional PostgreSQL

```bash
docker compose up -d
```

### 3. Run the Backend

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Install packages:
pip install -r requirements.txt
# Start FastAPI server:
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

> Note: Playwright automatically detects locally installed Google Chrome or Microsoft Edge. If neither is installed, run `playwright install chromium`.

### 4. Run the Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

## API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `POST` | `/api/analyze` | Validate URL, queue scan, return `scan_id` |
| `GET` | `/api/analyze/{scan_id}` | Poll live scan status & 10-step progress |
| `WS` | `/api/ws/{scan_id}` | Stream live scan step updates |
| `GET` | `/api/results/{scan_id}` | Retrieve completed full analysis results |
| `GET` | `/api/history` | List saved scan history (with search & category filter) |
| `DELETE` | `/api/history/{scan_id}` | Delete a scan, screenshots, and PDF |
| `GET` | `/api/report/{scan_id}` | Download generated PDF report |
| `GET` | `/api/status` | Check configured engine status (no secrets exposed) |

## Project Structure

```
webscore-ai/
├── frontend/
│   └── src/
│       ├── components/
│       ├── pages/
│       ├── dashboard/
│       ├── services/
│       ├── hooks/
│       ├── styles/
│       └── types/
├── backend/
│   └── app/
│       ├── api/
│       ├── analyzers/
│       ├── ai/
│       ├── scoring/
│       ├── database/
│       ├── security/
│       ├── models/
│       └── reports/
├── screenshots/
├── reports/
├── docker-compose.yml
├── .env.example
└── README.md
```
