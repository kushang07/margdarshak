from datetime import date
from typing import Optional, List

from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import get_db, init_db
from config import settings
import tally_client
from services import tally_service, analytics_service, claude_service

app = FastAPI(title="Margdarshak API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "https://margdarshak-e96e3.web.app",
        "https://margdarshak-e96e3.firebaseapp.com",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    init_db()


# ── Helpers ───────────────────────────────────────────────────────────────────

def default_date_range():
    today = date.today()
    fy_start = date(today.year if today.month >= 4 else today.year - 1, 4, 1)
    return fy_start, today


def parse_dates(from_date: Optional[str], to_date: Optional[str]):
    fy_start, today = default_date_range()
    fd = date.fromisoformat(from_date) if from_date else fy_start
    td = date.fromisoformat(to_date) if to_date else today
    return fd, td


def _load_all_data(db: Session, fd: date, td: date) -> dict:
    """Compute all analytics exactly once — no duplicate queries."""
    cashflow  = analytics_service.cash_flow_summary(db, fd, td)
    pnl       = analytics_service.pnl_summary(db, fd, td)
    inventory = analytics_service.inventory_summary(db)
    customers = analytics_service.customer_analytics(db, fd, td)
    vendors   = analytics_service.vendor_analytics(db, fd, td)
    kpis      = analytics_service.kpi_snapshot_from_data(cashflow, pnl, inventory, customers, vendors, db)
    return {
        "kpis": kpis,
        "cashflow": cashflow,
        "pnl": pnl,
        "inventory": inventory,
        "customers": customers,
        "vendors": vendors,
    }


# ── Status ────────────────────────────────────────────────────────────────────

@app.get("/api/status")
def status(db: Session = Depends(get_db)):
    from models import SyncLog, Voucher
    tally_connected = tally_client.ping()
    last_sync = db.query(SyncLog).order_by(SyncLog.completed_at.desc()).first()
    voucher_count = db.query(Voucher).count()
    return {
        "tally_connected": tally_connected,
        "api_key_configured": bool(settings.anthropic_api_key),
        "last_sync": last_sync.completed_at.isoformat() if last_sync and last_sync.completed_at else None,
        "has_data": voucher_count > 0,
        "voucher_count": voucher_count,
    }


# ── Sync / Demo ───────────────────────────────────────────────────────────────

class SyncRequest(BaseModel):
    from_date: Optional[str] = None
    to_date: Optional[str] = None


@app.post("/api/sync")
def sync_tally(req: SyncRequest, db: Session = Depends(get_db)):
    fd, td = parse_dates(req.from_date, req.to_date)
    if not tally_client.ping():
        raise HTTPException(status_code=503, detail="Tally Prime is not reachable. Enable HTTP server on port 9000.")
    try:
        return tally_service.sync_from_tally(db, fd, td)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/seed-demo")
def seed_demo(db: Session = Depends(get_db)):
    return tally_service.seed_demo_data(db)


# ── Chat ──────────────────────────────────────────────────────────────────────

class Message(BaseModel):
    role: str   # "user" or "assistant"
    content: str


class ChatRequest(BaseModel):
    messages: List[Message]
    from_date: Optional[str] = None
    to_date: Optional[str] = None


@app.post("/api/chat")
def chat(req: ChatRequest, db: Session = Depends(get_db)):
    """Non-streaming fallback (kept for compatibility)."""
    if not settings.anthropic_api_key:
        raise HTTPException(status_code=400, detail="ANTHROPIC_API_KEY is not set.")
    fd, td = parse_dates(req.from_date, req.to_date)
    data = _load_all_data(db, fd, td)
    try:
        reply = claude_service.chat(messages=[m.model_dump() for m in req.messages], **data)
        return {"reply": reply}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/chat/stream")
def chat_stream(req: ChatRequest, db: Session = Depends(get_db)):
    """Streaming SSE endpoint — returns tokens as they arrive from Claude."""
    if not settings.anthropic_api_key:
        raise HTTPException(status_code=400, detail="ANTHROPIC_API_KEY is not set.")
    fd, td = parse_dates(req.from_date, req.to_date)
    data = _load_all_data(db, fd, td)

    def generate():
        try:
            for chunk in claude_service.chat_stream(
                messages=[m.model_dump() for m in req.messages], **data
            ):
                # SSE format: "data: <chunk>\n\n"
                yield f"data: {chunk}\n\n"
            yield "data: [DONE]\n\n"
        except Exception as e:
            yield f"data: [ERROR] {str(e)}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ── Suggested Questions ───────────────────────────────────────────────────────

@app.get("/api/suggestions")
def suggestions(
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    fd, td = parse_dates(from_date, to_date)
    # Use the efficient single-pass load
    data = _load_all_data(db, fd, td)
    return {"questions": claude_service.suggested_questions(
        data["kpis"], data["pnl"], data["inventory"], data["customers"]
    )}


# ── Raw data endpoints (kept for debugging / future use) ──────────────────────

@app.get("/api/kpis")
def kpis(from_date: Optional[str] = Query(None), to_date: Optional[str] = Query(None), db: Session = Depends(get_db)):
    fd, td = parse_dates(from_date, to_date)
    return analytics_service.kpi_snapshot(db, fd, td)
