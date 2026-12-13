from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)


def test_private_routes(monkeypatch):
    monkeypatch.setenv("DASHBOARD_PASSWORD", "sample")
    for path in ["/dashboard", "/dashboard/summary", "/health", "/invoices", "/opportunities"]:
        assert client.get(path).status_code == 401
    for path in ["/agent/ask", "/webhooks/razorpay", "/recovery/INV001184/execute"]:
        assert client.post(path, json={}).status_code == 401
    assert client.get("/health", auth=("admin", "wrong")).status_code == 401
    assert client.get("/health", auth=("admin", "sample")).status_code == 200
    assert client.get("/healthz").status_code == 200
    monkeypatch.delenv("DASHBOARD_PASSWORD")
    assert client.get("/health", auth=("admin", "")).status_code == 503


def test_chat_requires_server_deepseek_key(monkeypatch):
    from unittest.mock import patch
    monkeypatch.setenv("DASHBOARD_PASSWORD", "sample")
    monkeypatch.setenv("GMI_API_KEY", "")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "other-key")
    auth = ("admin", "sample")
    assert client.get("/health", auth=auth).json()["active_provider"] == "unavailable"
    with patch("backend.agents.negotiator.run_deterministic_fallback") as fallback:
        res = client.post("/agent/ask", auth=auth, json={"message": "hii who are you?"})
        assert res.status_code == 503
        fallback.assert_not_called()


def test_server_controls_chat_model_and_preserves_question(monkeypatch):
    from unittest.mock import patch
    import requests
    monkeypatch.setenv("DASHBOARD_PASSWORD", "sample")
    monkeypatch.setenv("GMI_API_KEY", "server-secret")
    monkeypatch.setenv("GMI_MODEL", "deepseek-ai/DeepSeek-V4.1-Flash")
    auth = ("admin", "sample")
    payload = {"message": "hii who are you?", "invoice_id": "INV001974"}
    for field in ("model", "api_key", "provider"):
        assert client.post("/agent/ask", auth=auth, json={**payload, field: "override"}).status_code == 422
    with patch("requests.post") as post:
        post.return_value.json.return_value = {"choices": [{"message": {"content": "Hello!"}}]}
        res = client.post("/agent/ask", auth=auth, json=payload)
        assert res.json()["final_response"] == "Hello!"
        assert "server-secret" not in res.text
        assert post.call_args.args[0] == "https://api.gmi-serving.com/v1/chat/completions"
        body = post.call_args.kwargs["json"]
        assert body["model"] == "deepseek-ai/DeepSeek-V4.1-Flash"
        assert body["messages"][-1]["content"] == payload["message"]
        assert "INV001974" in body["messages"][0]["content"]
        post.side_effect = requests.Timeout("server-secret")
        res = client.post("/agent/ask", auth=auth, json=payload)
        assert res.status_code == 502
        assert "server-secret" not in res.text
        assert "fallback" not in res.text
