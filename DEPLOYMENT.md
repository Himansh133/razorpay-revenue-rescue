# Host Revenue Rescue at revenue.himansh.tech

## Current setup with Vercel and Render

1. In Vercel use the `main` branch, root directory `frontend`, Vite preset and output directory `dist`. Keep the existing domain and DNS pointed at Vercel. Remove any old `VITE_API_BASE_URL` setting. The Vercel build uses `/api`.
2. In the existing Render service deploy `main` from the repository root using the build and start commands in [render.yaml](render.yaml). Configure a strong private `DASHBOARD_PASSWORD`, `GMI_API_KEY` and persistent `DATABASE_URL` on Render. Set the health check to `/healthz`.
3. [Vercel routing](frontend/vercel.json) serves the React app at `/dashboard` and proxies `/api/*` and `/healthz` to `razorpay-revenue-rescue.onrender.com`. Update both destinations if the service moves.
4. Check `https://revenue.himansh.tech/healthz` for HTTP 200 and `/api/health` for HTTP 401 when signed out. A 503 with “Dashboard is not configured” means the Render password is missing. Open `/dashboard` in a private window and sign in as `admin` with the Render password. Refresh to check direct navigation.

## Alternative single-service deployment

Only follow the instructions below if moving the frontend and domain off Vercel.

Use the [updateLLM branch](https://github.com/Himansh133/razorpay-revenue-rescue/tree/updateLLM). The [Render Blueprint](render.yaml) builds React and runs FastAPI on one HTTPS origin. The landing page is public. The dashboard and business API require the operator's login. No separate frontend service, CORS configuration, or merge to main is needed.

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

## 3. Deploy the app from updateLLM

1. In Render select **New → Blueprint**. Connect the repository above. If prompted, grant the Render GitHub app access to it.
2. Name the Blueprint `revenue-rescue-preview`. Select **updateLLM** as the Blueprint branch and `render.yaml` at the repository root as the Blueprint path. The service branch inside the file is also `updateLLM`.
3. Supply the two requested secrets. Use the database URL for `DATABASE_URL` and the new GMI key for `GMI_API_KEY`. Never put keys in `VITE_*` variables.
4. Review the proposed resources and pricing before applying. Expect one Free Python web service in Singapore. If the service name is taken, choose a unique name in the Blueprint. Confirm the service source branch, then apply the Blueprint.
5. Open the service's **Events** and **Logs**. Wait for **Live**. On startup the app creates tables and seeds missing invoice records. No separate migration or frontend deployment is required.
6. Under **Environment**, retrieve the generated `DASHBOARD_PASSWORD` and save it in a password manager. The operator username is `admin`. This is a new password, independent of your local one. The server uses `GMI_MODEL=deepseek-ai/DeepSeek-V4.1-Flash`. Keep `VITE_API_BASE_URL` unset.
7. Copy the exact service URL Render assigned, including any suffix. Test its `/healthz` route for HTTP 200 and `{"status":"ok"}`, then open the root page. Try `/dashboard` in a private window and sign in.

If the Blueprint form cannot find the branch, use **New → Web Service** with the same repository and branch instead. Choose Python, Free, Singapore, leave **Root Directory** blank and set **Auto-Deploy** to Off. Copy the build and start commands, Python and Node versions, model and health path from [render.yaml](render.yaml). Set both secrets above and supply your own strong random ASCII `DASHBOARD_PASSWORD`, e.g. generated by `openssl rand -hex 32`. Leave the worker count at one. Pending payment links are held in process memory and reset on restart.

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
5. Run the checks below in a terminal. Expect 200 for the first two and 401 for the last two.

```bash
for path in / /healthz /dashboard /invoices; do
  curl -sS -o /dev/null -w "%{http_code} $path\n" "https://revenue.himansh.tech$path"
done
```

6. Open [the public page](https://revenue.himansh.tech/) and try the demo. Open [the dashboard](https://revenue.himansh.tech/dashboard), sign in, open a sample invoice and click **Explain this offer**. This uses GMI inference credits. Do not send outreach or create payment links to test sign-in.

## 5. Run the ten-minute health check

[Render Free](https://render.com/docs/free) spins down after 15 minutes without inbound traffic. The [Worker](keepalive/worker.mjs) runs outside Render on a [Cloudflare Cron Trigger](https://developers.cloudflare.com/workers/configuration/cron-triggers/). It sends one unauthenticated GET to `https://revenue.himansh.tech/healthz` every ten minutes, with a 90-second timeout. A failed response or invalid body marks the invocation failed. It uses no dashboard, database or GMI credentials. It checks the process only. It does not check the database or the model.

1. Finish DNS and HTTPS first. Sign in to a Cloudflare account with Workers enabled. This Worker needs no public route, custom domain or nameserver change.
2. From this repository's root on `updateLLM`, use Node 22.19+ and npm. Run the following. Authorize Wrangler in the browser and confirm the correct Cloudflare account. Review the deployment target and any account charges.

```bash
cd keepalive
node --test worker.test.mjs
npx wrangler@4.173.1 login
npx wrangler@4.173.1 whoami
npx wrangler@4.173.1 deploy --dry-run
npx wrangler@4.173.1 deploy
```

   With older Node versions, replace `npx wrangler@4.173.1` in each Wrangler command with `npx --yes -p node@22.22.0 -p wrangler@4.173.1 wrangler`.

3. Open **Workers & Pages → revenue-rescue-health → Settings → Triggers**. Confirm `*/10 * * * *` in UTC. Cron changes can take up to 15 minutes to propagate. Check scheduled invocation results in Cloudflare and the Render logs for successful `GET /healthz` requests. Your laptop may be off after deployment.
4. To stop the checks, set `triggers.crons` to `[]` in [wrangler.json](keepalive/wrangler.json) and redeploy the Worker. For a different host, update `HEALTH_URL` and the test expectation before redeploying.

**Limits.** This helps avoid idle cold starts. It cannot prevent maintenance, crashes, delayed triggers, quota suspension or database expiry. Render gives a workspace 750 Free instance hours per calendar month. One continuously running service uses up to 744 hours in a 31-day month, leaving just six hours for other free services. For production, select a paid web instance and persistent database. Disable this schedule when it is no longer needed.

## 6. Optional integrations and future changes

- For a payment demo, set Razorpay test credentials and a new random `RAZORPAY_WEBHOOK_SECRET` in Render. Register `https://revenue.himansh.tech/webhooks/razorpay` with the same secret for payment link paid events. Use only controlled test recipients before enabling Resend or Twilio. Never copy placeholder values from `.env.example` into production.
- For code changes, push to `updateLLM` and choose **Manual Deploy → Deploy latest commit** on the Render service. Code auto-deploy is off. [Blueprint sync](https://render.com/docs/infrastructure-as-code) can still apply changes to `render.yaml` separately. Deploy the Worker separately after edits to its config or code.
- To roll back a bad app release, select a previous successful deploy in Render's **Events** and use **Rollback**. Do not roll back to a version without authentication. Database changes and the Worker have independent lifecycles.
