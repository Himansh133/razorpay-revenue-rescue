import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import worker from "./worker.mjs";

const config = JSON.parse(readFileSync(new URL("./wrangler.json", import.meta.url)));

test("checks the public health route every ten minutes", async t => {
  assert.deepEqual(config.triggers.crons, ["*/10 * * * *"]);
  const request = t.mock.method(globalThis, "fetch", async () => Response.json({status: "ok"}));
  await worker.scheduled({}, config.vars);
  assert.equal(request.mock.callCount(), 1);
  const [url, options] = request.mock.calls[0].arguments;
  assert.equal(url, "https://revenue.himansh.tech/healthz");
  assert.equal(options.cache, "no-store");
});

test("reports HTTP failures and unexpected responses", async t => {
  const request = t.mock.method(globalThis, "fetch", async () => new Response(null, {status: 503}));
  await assert.rejects(worker.scheduled({}, config.vars), /503/);
  request.mock.mockImplementation(async () => Response.json({status: "unavailable"}));
  await assert.rejects(worker.scheduled({}, config.vars), /health check failed/);
});
