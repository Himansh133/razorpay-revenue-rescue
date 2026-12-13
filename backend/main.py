import os
import pandas as pd
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
import secrets
from fastapi import Request
from fastapi.security import HTTPBasic
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.config import DATA_DIR, BASE_DIR, RAZORPAY_WEBHOOK_SECRET, GMI_MODEL
from backend.models.schemas import (
    HealthResponse,
    AgentAskRequest,
    AgentAskResponse,
    DashboardSummaryResponse
)
from backend.services.analytics import scan_all_leaks
from backend.services.scoring import rank_invoices
from backend.services.optimizer import optimize as optimize_offer
from backend.ml.train import load_model, predict_acceptance
from backend.agents.negotiator import ask_deepseek, DeepSeekUnavailable
from backend.db.database import get_trail, get_trail_summary, log_event

from backend.api import opportunities, recovery, webhooks

# Shared in-memory data store
state_store = {
    "transactions_df": None,
    "customers_df": None,
    "invoices_df": None,
    "negotiations_df": None,
    "recovered_store": {},
    "executions_store": {}
}

# Inject data store into routers
opportunities.data_store = state_store
recovery.data_store = state_store
webhooks.data_store = state_store

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("--- Loading datasets & ML models at startup ---")
    tx_path = Path(DATA_DIR) / "transactions.csv"
    cust_path = Path(DATA_DIR) / "customers.csv"
    inv_path = Path(DATA_DIR) / "invoices.csv"
    neg_path = Path(DATA_DIR) / "negotiations.csv"

    if tx_path.exists():
        state_store["transactions_df"] = pd.read_csv(tx_path)
    if cust_path.exists():
        state_store["customers_df"] = pd.read_csv(cust_path)
    if inv_path.exists():
        state_store["invoices_df"] = pd.read_csv(inv_path)
    if neg_path.exists():
        state_store["negotiations_df"] = pd.read_csv(neg_path)

    from backend.db.database import init_db, SessionLocal
    from backend.db.models import InvoiceModel
    init_db()

    if state_store["invoices_df"] is not None:
        db = SessionLocal()
        try:
            for _, row in state_store["invoices_df"].iterrows():
                inv_id = str(row["invoice_id"])
                existing = db.query(InvoiceModel).filter(InvoiceModel.invoice_id == inv_id).first()
                if not existing:
                    new_inv = InvoiceModel(
                        invoice_id=inv_id,
                        customer_id=str(row["customer_id"]),
                        amount=float(row["amount"]),
                        status=str(row.get("status", "overdue")),
                        recovered_amount=0.0
                    )
                    db.add(new_inv)
            db.commit()
        except Exception as e:
            print(f"Error seeding DB invoices: {e}")
        finally:
            db.close()

    try:
        load_model()
    except Exception as e:
        print(f"Warning loading model: {e}")

    yield
    print("--- Shutting down backend ---")

app = FastAPI(
    title="Revenue Rescue API Backend",
    version="1.0.0",
    lifespan=lifespan
)

dist = BASE_DIR / "frontend" / "dist"
basic = HTTPBasic(auto_error=False)


@app.middleware("http")
async def private_dashboard(request: Request, call_next):
    path = request.url.path
    if path in {"/", "/healthz", "/favicon.svg"} or path.startswith("/assets/"):
        return await call_next(request)
    # External webhooks must pass signature verification in the webhook handler.
    if (path == "/webhooks/razorpay" and request.headers.get("x-razorpay-signature")
            and RAZORPAY_WEBHOOK_SECRET not in {"", "test_webhook_secret"}):
        return await call_next(request)
    if request.method != "GET" and request.headers.get("sec-fetch-site") in {"cross-site", "same-site"}:
        return JSONResponse({"detail": "Same origin required"}, status_code=403)
    password = os.getenv("DASHBOARD_PASSWORD")
    if not password:
        return JSONResponse({"detail": "Dashboard is not configured"}, status_code=503)
    try:
        credentials = await basic(request)
    except HTTPException:
        credentials = None
    if not credentials or credentials.username != "admin" or not secrets.compare_digest(
        credentials.password.encode(), password.encode()
    ):
        return JSONResponse({"detail": "Sign in required"}, status_code=401,
                            headers={"WWW-Authenticate": 'Basic realm="Revenue Rescue"'})
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/healthz")
def readiness():
    return {"status": "ok"}


@app.get("/")
@app.get("/dashboard")
def frontend():
    if not (dist / "index.html").exists():
        raise HTTPException(503, "Build the frontend with npm run build first")
    return FileResponse(dist / "index.html")


@app.get("/favicon.svg")
def favicon():
    return FileResponse(dist / "favicon.svg")


if (dist / "assets").exists():
    app.mount("/assets", StaticFiles(directory=dist / "assets"))

# Include API Routers
app.include_router(opportunities.router)
app.include_router(recovery.router)
app.include_router(webhooks.router)

@app.get("/health", response_model=HealthResponse, tags=["Health"])
def health_check():
    from backend.config import is_email_configured, is_sms_configured
    from backend.db.database import SessionLocal
    from sqlalchemy import text

    deepseek_key = os.getenv("GMI_API_KEY", "").strip()
    db_ok = True
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
    except Exception:
        db_ok = False

    return HealthResponse(
        status="ok",
        version="1.0.0",
        deepseek_configured=bool(deepseek_key),
        email_configured=is_email_configured(),
        sms_configured=is_sms_configured(),
        active_provider="deepseek" if deepseek_key else "unavailable",
        model=os.getenv("GMI_MODEL") or GMI_MODEL,
        database_connected=db_ok
    )

@app.get("/invoices/{invoice_id}/audit-trail", tags=["AUDIT-TRAIL"])
def get_invoice_audit_trail(invoice_id: str):
    trail = get_trail(invoice_id)
    summary_text = get_trail_summary(invoice_id)
    return {
        "status": "success",
        "invoice_id": invoice_id,
        "timeline_summary": summary_text,
        "events_count": len(trail),
        "events": [evt.dict() for evt in trail]
    }

@app.post("/agent/ask", response_model=AgentAskResponse, tags=["AGENT-BRAIN"])
def ask_agent(payload: AgentAskRequest):
    key = os.getenv("GMI_API_KEY", "").strip()
    if not key:
        raise HTTPException(503, "The recovery agent is unavailable. Contact your administrator.")
    try:
        return ask_deepseek(
            payload.message, state_store["invoices_df"], state_store["customers_df"],
            key=key, model=os.getenv("GMI_MODEL") or GMI_MODEL,
            invoice_id=payload.invoice_id, merchant_floor=payload.merchant_floor,
            conversation=[turn.model_dump() for turn in payload.conversation],
        )
    except DeepSeekUnavailable:
        raise HTTPException(502, "The agent could not respond. Check the audit trail before repeating any action.") from None


@app.get("/dashboard/summary", response_model=DashboardSummaryResponse, tags=["Dashboard"])
def get_dashboard_summary():
    tx_df = state_store.get("transactions_df")
    inv_df = state_store.get("invoices_df")
    cust_df = state_store.get("customers_df")

    leaks = scan_all_leaks(tx_df) if tx_df is not None else []
    total_leak_impact = sum(l["impact_rupees"] for l in leaks)

    if inv_df is not None and cust_df is not None:
        ranked_df = rank_invoices(inv_df, cust_df)
        overdue_sum = float(ranked_df["amount"].sum())
        overdue_count = len(ranked_df)

        recoverable = round(overdue_sum * 0.78, 2)
    else:
        overdue_sum = 0.0
        overdue_count = 0
        recoverable = 0.0

    from backend.db.database import SessionLocal
    from backend.db.models import InvoiceModel
    from sqlalchemy import func

    db = SessionLocal()
    try:
        db_recovered = db.query(func.sum(InvoiceModel.recovered_amount)).scalar()
        actually_recovered = float(db_recovered) if db_recovered is not None else 0.0
    except Exception:
        actually_recovered = sum(state_store["recovered_store"].values())
    finally:
        db.close()

    return DashboardSummaryResponse(
        total_revenue_at_risk=round(overdue_sum + total_leak_impact, 2),
        total_recoverable=round(recoverable, 2),
        total_actually_recovered=round(actually_recovered, 2),
        leaks_detected_count=len(leaks),
        overdue_invoices_count=overdue_count
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
