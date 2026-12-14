# Revenue Rescue — Automated Financial Recovery Engine

Revenue Rescue helps merchants review overdue invoices, compare settlement offers and follow up with Razorpay payment links.

[Deploy to revenue.himansh.tech and configure scheduled health checks](DEPLOYMENT.md)

---

## 📁 Repository Directory Architecture

```text
revenue-rescue/
│
├── backend/
│   ├── main.py                 # FastAPI entry point & app initialization
│   ├── config.py               # Environment configuration
│   │
│   ├── api/
│   │   ├── opportunities.py    # Revenue leak endpoints (LEAK-SCAN)
│   │   ├── recovery.py         # Recovery scoring & offer optimizer endpoints
│   │   └── webhooks.py         # Razorpay webhook signature verifier & parser
│   │
│   ├── agents/
│   │   ├── detective.py        # AI statistical anomaly scan agent
│   │   └── negotiator.py       # AI recovery decision narrator & tool loop
│   │
│   ├── services/
│   │   ├── analytics.py        # Z-test revenue leak calculations
│   │   ├── scoring.py          # Weighted heuristic invoice recovery score
│   │   ├── optimizer.py        # Candidate offer generator & floor filter
│   │   └── razorpay.py         # Razorpay payment link & webhook logic
│   │
│   ├── ml/
│   │   ├── train.py            # Train Logistic Regression model
│   │   └── model.pkl           # Saved scikit-learn model weights
│   │
│   ├── models/
│   │   └── schemas.py          # Pydantic data validation schemas
│   │
│   └── db/
│       ├── database.py         # SQLite connection & compliance log engine
│       └── models.py           # Audit event data models
│
├── data/
│   ├── customers.csv
│   ├── transactions.csv
│   ├── invoices.csv
│   └── negotiations.csv
│
├── scripts/
│   └── generate_data.py        # Synthetic dataset generator
│
├── frontend/
│   ├── src/
│   │   ├── pages/
│   │   │   ├── Dashboard.jsx
│   │   │   ├── Opportunities.jsx
│   │   │   └── RecoveryCase.jsx
│   │   │
│   │   ├── components/
│   │   │   ├── MetricCard.jsx
│   │   │   ├── OpportunityCard.jsx
│   │   │   ├── OfferTable.jsx
│   │   │   └── Timeline.jsx
│   │   │
│   │   └── api.js
│   │
│   └── package.json
│
├── .env
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Run locally

Use Python 3.12 and Node 22. Create a root `.env` if missing. Set `DASHBOARD_PASSWORD` to a long random ASCII password and `GMI_API_KEY` to your GMI Cloud key. The default model is `deepseek-ai/DeepSeek-V4.1-Flash`. Keep secrets out of the frontend and Git. Restart the server after changing these settings.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
(cd frontend && npm ci && npm run build)
uvicorn backend.main:app --host 127.0.0.1 --port 8143
```

Open [the public demo](http://127.0.0.1:8143/) or [the dashboard](http://127.0.0.1:8143/dashboard). Visitors can explore invoices and chat without signing in. For the [operator workspace](http://127.0.0.1:8143/operator), sign in with username `admin` and the dashboard password. Basic authentication is intended for one operator over HTTPS or localhost. Close the private browsing window to end a private session.

The public example runs in the browser. The dashboard sends agent prompts and tool results to DeepSeek via GMI Cloud when configured. Only the server operator sets the GMI Cloud key and model. Without a key, dashboard chat is unavailable and the separate invoice tools remain usable. A DeepSeek failure does not retry actions. Review the audit trail before repeating a request. Use only synthetic records and test credentials for demos.

For frontend development, run `npm run dev` in `frontend` with the API on port 8000. The Vite development server proxies API requests. Use the built app for deployment.

## Deploy to Render

Follow the [deployment guide](DEPLOYMENT.md) to publish the `updateLLM` branch, connect PostgreSQL and DNS, verify HTTPS and configure the optional ten-minute health check. Pushing this branch alone does not activate the Worker.
