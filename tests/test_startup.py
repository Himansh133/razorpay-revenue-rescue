import os
import subprocess
import sys

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker


def test_render_entrypoint_defers_scientific_imports():
    subprocess.run(
        [sys.executable, "-c", "import sys, backend.main; assert 'pandas' not in sys.modules"],
        env={**os.environ, "RENDER_SERVICE_ID": "test"}, check=True,
    )


def test_seed_batches_queries_and_preserves_paid_invoices():
    import pandas as pd
    from backend.db.database import seed_invoices
    from backend.db.models import InvoiceModel

    engine = create_engine("sqlite://")
    InvoiceModel.__table__.create(engine)
    sessions = sessionmaker(engine)
    frame = pd.DataFrame([
        dict(invoice_id=str(i), customer_id="demo", amount=100, status="overdue")
        for i in range(2002)
    ])
    reads = []

    @event.listens_for(engine, "before_cursor_execute")
    def count_reads(conn, cursor, statement, *args):
        if statement.startswith("SELECT"):
            reads.append(statement)

    with sessions.begin() as db:
        db.add(InvoiceModel(invoice_id="1", customer_id="demo", amount=100, status="paid"))
    with sessions.begin() as db:
        seed_invoices(db, frame)
    assert len(reads) <= 5
    with sessions() as db:
        assert db.query(InvoiceModel).count() == len(frame)
        assert db.get(InvoiceModel, "1").status == "paid"


def test_render_blocks_requests_until_ready(monkeypatch):
    from threading import Event
    from fastapi.testclient import TestClient
    from backend.application import app
    from backend.main import render_app

    monkeypatch.setenv("DASHBOARD_PASSWORD", "sample")
    release = Event()

    def delayed_load():
        assert release.wait(5)
        return app

    with TestClient(render_app(delayed_load)) as client:
        try:
            assert client.get("/healthz").status_code == 503
            assert client.get("/invoices").status_code == 503
        finally:
            release.set()
        for _ in range(100):
            if client.get("/healthz").status_code == 200:
                break
        assert client.get("/healthz").json() == {"status": "ok"}
        assert client.get("/invoices").status_code == 401
