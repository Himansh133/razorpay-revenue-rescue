"""Public dashboard routes for the bundled sample data."""
import os
from collections import deque
from threading import Lock
from time import monotonic

from fastapi import APIRouter, HTTPException, Request

from backend.api import opportunities, recovery
from backend.models.schemas import (
    AgentAskRequest, AgentAskResponse, ExecuteRequest, InvoiceDetailResponse,
    InvoicesResponse, OpportunitiesResponse, RecommendRequest, RecommendResponse,
)
from backend.services.razorpay import create_payment_link


def budget():
    # A single Render process serves this deployment. Bound total spend even
    # when requests come through a shared proxy or rotate addresses.
    calls = deque()
    lock = Lock()

    def reserve(request):
        client = request.client.host if request.client else "unknown"
        with lock:
            now = monotonic()
            while calls and calls[0][0] <= now - 3600:
                calls.popleft()
            recent = [ip for t, ip in calls if t > now - 60]
            if len(calls) >= 120 or len(recent) >= 20 or recent.count(client) >= 8:
                raise HTTPException(429, "Request limit reached. Please try again later.")
            calls.append((now, client))
    return reserve


def visitor_router(summary, chat):
    router = APIRouter(prefix="/public", tags=["Visitors"])
    reserve_chat = budget()
    reserve_link = budget()
    router.get("/dashboard/summary")(summary)
    router.get("/invoices", response_model=InvoicesResponse)(recovery.list_overdue_invoices)
    router.get("/invoices/{invoice_id}", response_model=InvoiceDetailResponse)(recovery.get_invoice_detail)
    router.get("/opportunities", response_model=OpportunitiesResponse)(opportunities.get_revenue_opportunities)

    @router.get("/health")
    def availability():
        return {"status": "ok", "deepseek_configured": bool(os.getenv("GMI_API_KEY", "").strip())}

    @router.post("/agent/ask", response_model=AgentAskResponse)
    def ask(request: Request, payload: AgentAskRequest):
        if len(payload.message) > 2000 or sum(len(t.content) for t in payload.conversation) > 12000:
            raise HTTPException(422, "Please shorten your question or start a new chat.")
        reserve_chat(request)
        return chat(payload, visitor=True)

    @router.post("/recovery/{invoice_id}/recommend", response_model=RecommendResponse)
    def recommend(invoice_id: str, payload: RecommendRequest):
        return recovery.calculate_offer(invoice_id, payload, audit=False)

    @router.post("/recovery/{invoice_id}/execute")
    def test_link(request: Request, invoice_id: str, payload: ExecuteRequest):
        reserve_link(request)
        detail = recovery.get_invoice_detail(invoice_id)
        from backend.services.optimizer import generate_candidate_offers
        if payload.offer_amount not in {a for a, _, _ in generate_candidate_offers(detail.amount)}:
            raise HTTPException(422, "Select an offer from this invoice.")
        try:
            link = create_payment_link(invoice_id, payload.offer_amount, visitor=True)
        except HTTPException:
            raise HTTPException(503, "Razorpay test links are unavailable. You can still preview the offer.") from None
        return {"status": "success", "payment_link_url": link["short_url"]}

    return router
