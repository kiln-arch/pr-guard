// Pages Advanced Mode worker: /api/scan + /api/health, everything else via ASSETS.
const VERSION = "0.1.0";
const HEADERS = {
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "strict-origin-when-cross-origin",
};

function json(data, status = 200) {
  return new Response(JSON.stringify(data, null, 2), {
    status,
    headers: { ...HEADERS, "Content-Type": "application/json; charset=utf-8",
               "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "POST, GET, OPTIONS",
               "Access-Control-Allow-Headers": "Content-Type" },
  });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "OPTIONS") return json({ ok: true });
    if (url.pathname === "/api/health" && request.method === "GET") {
      return json({ ok: true, service: "pr-guard", version: VERSION, runtime: "cloudflare-pages" });
    }
    if (url.pathname === "/api/scan" && request.method === "POST") {
      let body;
      try { body = await request.json(); }
      catch { return json({ error: "Expected JSON body: {diff: '...'}" }, 400); }
      const diff = typeof body.diff === "string" ? body.diff : "";
      if (!diff.trim()) return json({ error: "diff is required" }, 400);
      if (diff.length > 512000) return json({ error: "diff exceeds 512 KB limit" }, 413);
      const result = scan(diff);
      return json({
        version: VERSION,
        files_scanned: result.files.length,
        checks: CHECKS.map(([rule, description]) => ({
          rule, description, status: result.failed.has(rule) ? "FAIL" : "PASS",
        })),
        findings: result.findings.map(({ rule, sev, file, line, evidence, fix }) => ({
          rule, severity: sev, file, line, evidence, recommendation: fix,
        })),
        summary: {
          critical: result.findings.filter(f => f.sev === "critical").length,
          high: result.findings.filter(f => f.sev === "high").length,
          medium: result.findings.filter(f => f.sev === "medium").length,
          total: result.findings.length,
        },
      });
    }
    return env.ASSETS.fetch(request);
  }
};
