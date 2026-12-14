from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.application import app
from backend.services import razorpay

client = TestClient(app)


def test_public_access_without_operator_password(monkeypatch):
    monkeypatch.delenv("DASHBOARD_PASSWORD", raising=False)
    assert client.get("/public/health").status_code == 200
    assert client.get("/dashboard").status_code != 401
    assert client.get("/public/invoices/INV001974/audit-trail").status_code == 404
    assert client.post("/public/recovery/INV001974/outreach").status_code == 404
    assert client.post("/public/webhooks/razorpay").status_code == 404
    assert client.get("/health").status_code == 503


def test_public_chat_and_disallowed_tools(monkeypatch):
    monkeypatch.setenv("GMI_API_KEY", "server-secret")
    with patch("requests.post") as post, patch("backend.agents.negotiator.execute_agent_tool") as tool:
        def reply(message):
            post.return_value.json.return_value = {"choices": [{"message": message}]}
            return client.post("/public/agent/ask", json={"message": "Hi"})

        res = reply({"content": "Hello"})
        assert res.json()["final_response"] == "Hello"
        assert "server-secret" not in res.text
        assert {t["function"]["name"] for t in post.call_args.kwargs["json"]["tools"]} == {
            "rank_invoices", "get_customer_profile", "optimize_offer"
        }
        for name in ("create_payment_link", "send_recovery_message"):
            res = reply({"tool_calls": [{"id": "1", "function": {"name": name, "arguments": "{}"}}]})
            assert res.status_code == 502
        tool.assert_not_called()


def test_public_link_is_test_only_and_has_no_recipient(monkeypatch):
    monkeypatch.setattr(razorpay, "RAZORPAY_KEY_SECRET", "sample")
    with patch("backend.api.recovery.get_invoice_detail") as detail, patch("requests.post") as post:
        detail.return_value.amount = 1000
        url = "/public/recovery/INV001974/execute"
        monkeypatch.setattr(razorpay, "RAZORPAY_KEY_ID", "rzp_live_example")
        assert client.post(url, json={"offer_amount": 950}).status_code == 503
        post.assert_not_called()
        monkeypatch.setattr(razorpay, "RAZORPAY_KEY_ID", "rzp_test_example")
        post.return_value.status_code = 200
        post.return_value.json.return_value = {"id": "demo", "short_url": "https://example.com/test"}
        assert client.post(url, json={"offer_amount": 1}).status_code == 422
        assert client.post(url, json={"offer_amount": 950}).status_code == 200
        body = post.call_args.kwargs["json"]
        assert "customer" not in body and not body["reminder_enable"]
        assert not any(body["notify"].values())
        assert "invoice_id" not in body["notes"]


def test_request_limit():
    from backend.api.visitors import budget
    from types import SimpleNamespace
    request = SimpleNamespace(client=None)
    from fastapi import HTTPException
    import pytest
    reserve = budget()
    for _ in range(8):
        reserve(request)
    with pytest.raises(HTTPException) as exc:
        reserve(request)
    assert exc.value.status_code == 429
