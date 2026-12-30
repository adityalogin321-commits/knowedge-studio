// Cloudflare Pages _worker.js — Keyless Media API + Storage Proxy for knowedge Studio
// Proxies audio streams (rewriting audio/x-m4p -> audio/mp4) with SSRF guard.
// Forwards both /api/* and /storage/* to env.BACKEND_ORIGIN when configured,
// and returns a clear JSON 503 if BACKEND_ORIGIN is missing instead of HTML index.html.

function isBlockedHost(hostname) {
  const h = (hostname || "").toLowerCase();
  if (!h || h === "localhost" || h.endsWith(".local") || h === "::1" || h === "[::1]") return true;
  if (/^(127\.|10\.|192\.168\.|169\.254\.|0\.)/.test(h)) return true;
  if (/^172\.(1[6-9]|2[0-9]|3[0-1])\./.test(h)) return true;
  return false;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const cors = {
      "Access-Control-Allow-Origin": "*",
      "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type, Authorization, Range",
    };

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: cors });
    }

    if (url.pathname === "/api/proxy/audio") {
      const target = url.searchParams.get("url");
      if (!target || !/^https?:\/\//.test(target)) {
        return new Response("Invalid audio URL", { status: 400, headers: cors });
      }
      try {
        const parsedTarget = new URL(target);
        if (isBlockedHost(parsedTarget.hostname)) {
          return new Response("Blocked private/local audio host", { status: 400, headers: cors });
        }
      } catch {
        return new Response("Malformed audio URL", { status: 400, headers: cors });
      }
      const upstream = await fetch(target, {
        headers: { "User-Agent": "knowedge-studio/1.0 (+https://www.youtube.com/@weknowedge)" },
      });
      const headers = new Headers(upstream.headers);
      let ct = headers.get("content-type") || "audio/mpeg";
      if (ct.includes("m4p") || target.includes("mzstatic.com") || target.endsWith(".m4a")) {
        ct = "audio/mp4";
      }
      headers.set("content-type", ct);
      headers.set("Access-Control-Allow-Origin", "*");
      headers.set("Accept-Ranges", "bytes");
      return new Response(upstream.body, { status: upstream.status, headers });
    }

    // Diagnostic endpoint to verify BACKEND_ORIGIN status cleanly
    if (url.pathname === "/api/cloud-diag") {
      const rawOrigin = (env.BACKEND_ORIGIN || env.BACKEND_URL || "").trim();
      return new Response(
        JSON.stringify({
          configured: Boolean(rawOrigin),
          origin_host: rawOrigin ? rawOrigin.replace(/^https?:\/\//i, "").split("/")[0] : null,
        }),
        { status: 200, headers: { ...cors, "Content-Type": "application/json; charset=utf-8" } }
      );
    }

    // Forward /api/* AND /storage/* (rendered MP4s, thumbnails, uploads) to configured backend origin
    if (url.pathname.startsWith("/api/") || url.pathname.startsWith("/storage/")) {
      let backendBase = (env.BACKEND_ORIGIN || env.BACKEND_URL || "").trim();
      if (!backendBase) {
        return new Response(
          JSON.stringify({
            detail:
              "Cloud backend not connected: set BACKEND_ORIGIN in Cloudflare Pages → Settings → Environment Variables (e.g. your Render URL), or switch to PC Power mode in the top bar.",
            error: "BACKEND_ORIGIN_MISSING",
          }),
          {
            status: 503,
            headers: { ...cors, "Content-Type": "application/json; charset=utf-8" },
          }
        );
      }
      if (!/^https?:\/\//i.test(backendBase)) {
        backendBase = "https://" + backendBase;
      }
      const dest = backendBase.replace(/\/+$/, "") + url.pathname + url.search;

      // Strip Cloudflare Host & cf-* headers so Render/Railway/Fly edge routers accept the proxied request!
      const fwdHeaders = new Headers();
      for (const [k, v] of request.headers.entries()) {
        const low = k.toLowerCase();
        if (
          low === "host" ||
          low.startsWith("cf-") ||
          low === "x-forwarded-host" ||
          low === "x-forwarded-proto" ||
          low === "x-real-ip" ||
          low === "cdn-loop"
        ) {
          continue;
        }
        fwdHeaders.set(k, v);
      }

      try {
        const resp = await fetch(dest, {
          method: request.method,
          headers: fwdHeaders,
          body: request.method !== "GET" && request.method !== "HEAD" ? request.body : undefined,
          redirect: "follow",
        });
        const h = new Headers(resp.headers);
        Object.entries(cors).forEach(([k, v]) => h.set(k, v));
        return new Response(resp.body, { status: resp.status, headers: h });
      } catch (err) {
        return new Response(
          JSON.stringify({
            detail: "Cloud backend is waking up or unreachable. Wait 20–30s and retry, or switch to PC Power mode.",
            error: String(err),
          }),
          {
            status: 502,
            headers: { ...cors, "Content-Type": "application/json; charset=utf-8" },
          }
        );
      }
    }

    // Static assets (SPA fallback)
    return env.ASSETS.fetch(request);
  },
};
