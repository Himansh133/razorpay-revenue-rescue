# Host Revenue Rescue at revenue.himansh.tech

## Current setup with Vercel and Render

1. In Vercel use the `main` branch, root directory `frontend`, Vite preset and output directory `dist`. Keep the existing domain and DNS pointed at Vercel. Remove any old `VITE_API_BASE_URL` setting. The Vercel build uses `/api`.
2. In the existing Render service deploy `main` from the repository root using the build and start commands in [render.yaml](render.yaml). Configure a strong private `DASHBOARD_PASSWORD`, `GMI_API_KEY` and persistent `DATABASE_URL` on Render. Set the health check to `/healthz`. On Render the port opens before initialization. Expect HTTP 503 until the logs show `Revenue Rescue ready`. If startup fails, check the last initialization stage in Logs.
3. [Vercel routing](frontend/vercel.json) serves the React app at `/dashboard` and proxies `/api/*` and `/healthz` to `razorpay-revenue-rescue.onrender.com`. Update both destinations if the service moves.
4. Check `https://revenue.himansh.tech/healthz` for HTTP 200 and `/api/health` for HTTP 401 when signed out. A 503 with “Dashboard is not configured” means the Render password is missing. Open `/dashboard` in a private window. It should load without credentials. Check `/api/public/health` for HTTP 200 and `deepseek_configured` before testing chat. Use `/operator` for the original private controls with username `admin` and the Render password.

The public dashboard exposes invoice IDs, customer IDs, metrics and balances. Use only the synthetic dataset. A small snapshot keeps the overview and sample cases visible during cold starts. Public Razorpay links require test credentials. Reminders are previews and payment simulations stay in the browser. Visitor chat uses GMI credits. Chat and test links each allow up to 8 requests per client per minute, 20 per minute overall and 120 per hour per server process. Restarts reset these counters. Set a provider spending limit as well.

## Alternative single-service deployment

Only follow the instructions below if moving the frontend and domain off Vercel.

Use the [main branch](https://github.com/Himansh133/razorpay-revenue-rescue/tree/main). The [Render Blueprint](render.yaml) builds React and runs FastAPI on one HTTPS origin. The landing page is public. The dashboard is public. Operator controls require sign-in at `/operator`.

## 1. Prepare the accounts and secrets

1. Sign in to [Render](https://dashboard.render.com/) and connect GitHub. Allow access to `Himansh133/razorpay-revenue-rescue`.
2. In GMI Cloud, revoke the key previously shared in chat and create a replacement with inference access. Use the new key only as a backend secret. If you run locally, update your ignored `.env` and restart FastAPI.
3. Open the DNS control panel for `himansh.tech`. Its nameservers were under `tech-domains.*.orderbox-dns.com` when this guide was prepared. Check with `dig +short NS himansh.tech` if the provider changes.
4. If an older Render service exists, check which database, domain, and webhooks it uses. This guide creates a separate deployment. Keep the old service isolated from the new database, keys, and webhooks. A new service does not secure an old endpoint.
5. Review the bundled CSV files before going live. Use only demo data and test payment credentials. Keep customer information and secrets out of the public repository.

## 2. Create PostgreSQL

1. In the Render workspace select **New → Postgres**. Name it `revenue-rescue-db`. Select **Singapore** to match the Blueprint. If you change the region, change it in both places.
2. Review the cost and select a plan. [Free Render Postgres expires after 30 days](https://render.com/docs/free). Use persistent PostgreSQL for longer use. The default SQLite file on a free web service can disappear on restart or deploy.
3. Create the database. When available, open **Info → Connections** or **Connect** and copy the [Internal Database URL](https://render.com/docs/postgresql-creating-connecting). Both services must use the same account and region. Keep the URL private. A separately hosted PostgreSQL database can instead supply its own TLS connection URL.

## 3. Deploy the app from main

1. In Render select **New → Blueprint**. Connect the repository above. If prompted, grant the Render GitHub app access to it.
2. Name the Blueprint `revenue-rescue-preview`. Select **main** as the Blueprint branch and `render.yaml` at the repository root as the Blueprint path. The service branch inside the file is also `main`.
3. Supply the two requested secrets. Use the database URL for `DATABASE_URL` and the new GMI key for `GMI_API_KEY`. Never put keys in `VITE_*` variables.
4. Review the proposed resources and pricing before applying. Expect one Free Python web service in Singapore. If the service name is taken, choose a unique name in the Blueprint. Confirm the service source branch, then apply the Blueprint.
5. Open the service's **Events** and **Logs**. Wait for **Live**. On startup the app creates tables and seeds missing invoice records. No separate migration or frontend deployment is required.
6. Under **Environment**, retrieve the generated `DASHBOARD_PASSWORD` and save it in a password manager. The operator username is `admin`. This is a new password, independent of your local one. The server uses `GMI_MODEL=deepseek-ai/DeepSeek-V4.1-Flash`. Keep `VITE_API_BASE_URL` unset.
7. Copy the exact service URL Render assigned, including any suffix. Test its `/healthz` route for HTTP 200 and `{"status":"ok"}`, then open the root page. Check anonymous access to `/dashboard` and sign in at `/operator`.

If the Blueprint form cannot find the branch, use **New → Web Service** with the same repository and branch instead. Choose Python, Free, Singapore, leave **Root Directory** blank and set **Auto-Deploy** to **On Commit**. Copy the build and start commands, Python and Node versions, model and health path from [render.yaml](render.yaml). Set both secrets above and supply your own strong random ASCII `DASHBOARD_PASSWORD`, e.g. generated by `openssl rand -hex 32`. Leave the worker count at one. Pending payment links are held in process memory and reset on restart.

## 4. Connect the subdomain

1. On the Render web service open **Settings → Custom Domains**. Check that `revenue.himansh.tech` is listed. If missing, select **Add Custom Domain**, enter the hostname and save.
2. In your domain provider's **Manage DNS** area for `himansh.tech`, open **CNAME Records → Add**. Check whether `revenue` already serves anything. Resolve any conflicting A, AAAA or CNAME at that exact label before changing it. Preserve the root domain, www, email, nameservers and all unrelated records.
3. Enter these values and save.

| Field | Value |
| --- | --- |
| Type | CNAME |
| Host or name | `revenue` if the panel appends `.himansh.tech`, otherwise `revenue.himansh.tech` |
| Target or alias | The service hostname copied in step 3, e.g. `your-service.onrender.com` |
| TTL | 300 seconds if supported, otherwise the provider default |

Use just the hostname, without `https://`, a slash or a path. Check that the panel did not append `.himansh.tech` to the target. Some zone editors accept a trailing dot for a fully qualified target.

4. Run `dig +short CNAME revenue.himansh.tech`. Once the answer matches Render's hostname, select **Verify** in Render. Wait for **Verified** and a valid HTTPS certificate. If Render asks for an additional ownership record, copy its exact name and value from the dashboard. [Render DNS instructions](https://render.com/docs/configure-other-dns) and [certificate troubleshooting](https://render.com/docs/custom-domains) cover propagation and verification.
5. Run the checks below in a terminal. Expect 200 for the first four and 401 for the last two.

```bash
for path in / /healthz /dashboard /public/health /operator /invoices; do
  curl -sS -o /dev/null -w "%{http_code} $path\n" "https://revenue.himansh.tech$path"
done
```

6. Open [the public page](https://revenue.himansh.tech/) and try the demo. Open [the dashboard](https://revenue.himansh.tech/dashboard), open a sample invoice and click **Explain this offer**. This uses GMI inference credits. Do not send outreach or create payment links to test sign-in.

## 5. Run the ten-minute health check

[GitHub Actions](https://github.com/Himansh133/razorpay-revenue-rescue/actions/workflows/render-health.yml) is scheduled to check Render through https://revenue.himansh.tech/healthz every ten minutes at minutes 03, 13, 23, 33, 43 and 53 UTC. The workflow runs from main without secrets. Use **Run workflow** for a manual check or **Disable workflow** to stop it. Leave the alternative Cloudflare Worker disabled to avoid duplicate requests.

The check expects HTTP 200 and JSON status `ok` from `/healthz`. Vercel proxies this route to Render. Within a four-minute window, the check waits 60 seconds after HTTP 429 and 15 seconds after other transient errors. A missing route fails the check. A successful check confirms the process answered. Verify dashboard authentication and data separately.

[GitHub schedules](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) can be delayed or dropped. Public repositories can have schedules disabled after 60 days of inactivity. [Render Free](https://render.com/docs/free) spins down after 15 minutes without traffic.

**Limits.** This helps avoid idle cold starts. It cannot prevent maintenance, crashes, delayed triggers, quota suspension or database expiry. Render gives a workspace 750 Free instance hours per calendar month. One continuously running service uses up to 744 hours in a 31-day month, leaving just six hours for other free services. For production, select a paid web instance and persistent database. Disable this schedule when it is no longer needed.

## 6. Optional integrations and future changes

- For a payment demo, set Razorpay test credentials and a new random `RAZORPAY_WEBHOOK_SECRET` in Render. Register `https://revenue.himansh.tech/webhooks/razorpay` with the same secret for payment link paid events. Use only controlled test recipients before enabling Resend or Twilio. Never copy placeholder values from `.env.example` into production.
- For code changes, push to `main` and verify the new commit in Render Events. For an existing service set **Branch** to **main** and **Auto-Deploy** to **On Commit**. If the commit is missing, choose **Manual Deploy → Deploy latest commit**. [Blueprint sync](https://render.com/docs/infrastructure-as-code) can still apply changes to `render.yaml` separately. GitHub reads the health workflow from main.
- To roll back a bad app release, select a previous successful deploy in Render's **Events** and use **Rollback**. Do not roll back to a version without authentication. Database changes and the health workflow have independent lifecycles.
