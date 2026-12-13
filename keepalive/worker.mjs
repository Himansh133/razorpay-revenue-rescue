export default {
  async scheduled(_event, env) {
    const response = await fetch(env.HEALTH_URL, {
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(90_000),
    });
    if (!response.ok || (await response.json()).status !== "ok") {
      throw new Error(`Revenue Rescue health check failed (HTTP ${response.status})`);
    }
  },
};
