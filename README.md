# Tally Insights — Business Intelligence Platform

A full-stack BI platform that pulls data from **Tally Prime / Tally ERP 9** and uses **Claude AI** to generate actionable business insights for small businesses.

---

## Features

| Module | What you get |
|---|---|
| **Dashboard** | Revenue, profit, cash, receivables, payables — at a glance |
| **Profit & Loss** | Monthly revenue vs COGS vs expenses, margin trends, expense breakdown |
| **Cash Flow** | Inflow/outflow by month, net cash, running balance |
| **Inventory** | Stock value by category, slow-moving item alerts |
| **Customers & Vendors** | Sales/purchases, outstanding dues, collection rate |
| **AI Insights** | Claude-generated health score, risks, opportunities, action items + Q&A |

---

## Architecture

```
tally-insights/
├── backend/              # FastAPI + SQLAlchemy + Anthropic SDK
│   ├── main.py           # API routes
│   ├── tally_client.py   # Tally Prime XML API client
│   ├── models.py         # SQLite data models
│   ├── services/
│   │   ├── tally_service.py     # Sync + demo data seeder
│   │   ├── analytics_service.py # Business analytics computations
│   │   └── claude_service.py    # Claude AI insights
│   └── requirements.txt
└── frontend/             # React + Vite + Tailwind + Recharts
    └── src/
        └── components/   # Dashboard, PnL, CashFlow, Inventory, CustomerVendor, AIInsights
```

---

## Setup

### 1. Prerequisites

- Python 3.11+
- Node.js 18+
- Tally Prime running (optional — demo data mode available)
- Anthropic API key (optional — needed for AI Insights tab)

### 2. Backend

```bash
cd tally-insights/backend

# Create .env from template
cp ../.env.example .env
# Edit .env: set ANTHROPIC_API_KEY

# Install dependencies
pip install -r requirements.txt

# Start the API server
uvicorn main:app --reload --port 8000
```

### 3. Frontend

```bash
cd tally-insights/frontend

npm install
npm run dev
```

Open **http://localhost:5173**

---

## Connecting Tally Prime

1. Open **Tally Prime**
2. Go to **Gateway of Tally → F12: Configure → Advanced Configuration**
3. Enable **"Allow TallyPrime to act as HTTP Server"**
4. Set **Port** to `9000`
5. Set `TALLY_HOST=localhost` and `TALLY_PORT=9000` in `.env`
6. Click **"Sync from Tally"** in the sidebar

**No Tally?** Click **"Load Demo Data"** in the sidebar to populate 12 months of realistic data instantly.

---

## Environment Variables

| Variable | Description | Default |
|---|---|---|
| `TALLY_HOST` | Tally server hostname | `localhost` |
| `TALLY_PORT` | Tally HTTP port | `9000` |
| `ANTHROPIC_API_KEY` | From console.anthropic.com | — |
| `DATABASE_URL` | SQLite path | `sqlite:///./tally_insights.db` |

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/status` | Connection + sync status |
| `POST` | `/api/sync` | Sync data from Tally |
| `POST` | `/api/seed-demo` | Load demo data |
| `GET` | `/api/kpis` | Dashboard KPIs |
| `GET` | `/api/cashflow` | Cash flow analysis |
| `GET` | `/api/pnl` | Profit & Loss |
| `GET` | `/api/inventory` | Inventory intelligence |
| `GET` | `/api/customers` | Customer analytics |
| `GET` | `/api/vendors` | Vendor analytics |
| `GET` | `/api/insights` | Claude AI business insights |
| `POST` | `/api/ask` | Ask Claude a business question |

All date-range endpoints accept `?from_date=YYYY-MM-DD&to_date=YYYY-MM-DD`. Default: current financial year (Apr 1 to today).
