#!/usr/bin/env python3
"""Deploy pr-guard to Cloudflare Workers using session credentials.

Never prints the API token. Reads CLOUDFLARE_API_TOKEN from the environment,
or --creds <file> (default: the session temp-creds file if present).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site", "index.html")
TEMPLATE = os.path.join(ROOT, "deploy", "worker-template.js")
DEFAULT_CREDS = ""  # optional local path to a creds file; CLOUDFLARE_API_TOKEN preferred
API = "https://api.cloudflare.com/client/v4"


def token_from_args(args) -> str:
    if os.environ.get("CLOUDFLARE_API_TOKEN"):
        return os.environ["CLOUDFLARE_API_TOKEN"].strip()
    path = args.creds
    if path and os.path.exists(path):
        text = open(path, encoding="utf-8").read()
        m = re.search(r"cfut_[A-Za-z0-9_]+", text)
        if m:
            return m.group(0)
    raise SystemExit("No Cloudflare token: set CLOUDFLARE_API_TOKEN or pass --creds <file>")


def cf(token: str, method: str, path: str, body=None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
    req = urllib.request.Request(API + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(raw)
        except json.JSONDecodeError:
            return e.code, {"raw": raw[:400]}


def build_worker(checkout_url: str) -> str:
    html = open(SITE, encoding="utf-8").read()
    if checkout_url:
        html, n = re.subn(r'^const CHECKOUT_URL = "[^"]*";',
                          'const CHECKOUT_URL = "' + checkout_url.replace("\\", "\\\\").replace('"', '\\"') + '";',
                          html, count=1, flags=re.M)
        if not n:
            raise SystemExit("Could not set CHECKOUT_URL in site/index.html")
    site_js = re.findall(r"<script>(.*?)</script>", html, re.S)[0]
    start = site_js.index("const CHECKS = [")
    end = site_js.index("let lastReportMd")
    scanner = site_js[start:end]
    template = open(TEMPLATE, encoding="utf-8").read()
    return scanner + "\n\n" + template.replace("__PAGE_HTML__", json.dumps(html))


def main() -> int:
    ap = argparse.ArgumentParser(description="Deploy pr-guard Worker to Cloudflare")
    ap.add_argument("--creds", default=DEFAULT_CREDS if os.path.exists(DEFAULT_CREDS) else "")
    ap.add_argument("--account-id", default="")
    ap.add_argument("--name", default="pr-guard")
    ap.add_argument("--checkout-url", default="", help="Whop direct checkout link to bake into the page")
    args = ap.parse_args()
    tok = token_from_args(args)

    if not args.account_id:
        s, d = cf(tok, "GET", "/accounts")
        if s != 200 or not d.get("result"):
            raise SystemExit(f"Could not list Cloudflare accounts: {d}")
        acct = d["result"][0]["id"]
        print(f"Account: {d['result'][0].get('name')} ({acct})")
    else:
        acct = args.account_id

    script = build_worker(args.checkout_url)
    # Workers Script API: ES module upload via multipart with main_module metadata
    boundary = "----prguard" + os.urandom(8).hex()
    metadata = json.dumps({"main_module": "worker.js", "compatibility_date": "2026-01-01"})
    parts = [
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"metadata\"\r\n"
        f"Content-Type: application/json\r\n\r\n{metadata}\r\n",
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"worker.js\"; filename=\"worker.js\"\r\n"
        f"Content-Type: application/javascript+module\r\n\r\n{script}\r\n",
        f"--{boundary}--\r\n",
    ]
    payload = "".join(parts).encode("utf-8")
    req = urllib.request.Request(
        f"{API}/accounts/{acct}/workers/scripts/{urllib.parse.quote(args.name)}",
        data=payload,
        headers={"Authorization": "Bearer " + tok,
                 "Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="PUT",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            res = json.load(r)
        print(f"Deployed worker '{args.name}': success={res.get('success')}")
    except urllib.error.HTTPError as e:
        print(f"Deploy failed ({e.code}): {e.read().decode('utf-8', 'replace')[:600]}", file=sys.stderr)
        return 1

    s, sub = cf(tok, "GET", f"/accounts/{acct}/workers/subdomain")
    subdomain = sub.get("result", {}).get("subdomain") if s == 200 and isinstance(sub.get("result"), dict) else None
    if not subdomain:
        candidate = "pr-guard-" + acct[:6]
        s2, res2 = cf(tok, "POST", f"/accounts/{acct}/workers/subdomain", {"subdomain": candidate})
        subdomain = res2.get("result", {}).get("subdomain") if s2 == 200 else None
        if not subdomain:
            print(f"Note: could not configure workers.dev subdomain: {res2}")
    if subdomain:
        s3, dom = cf(tok, "GET", f"/accounts/{acct}/workers/scripts/{args.name}/subdomains")
        if s3 == 200 and args.name not in (dom.get("result") or []):
            cf(tok, "PUT", f"/accounts/{acct}/workers/scripts/{args.name}/subdomains/{subdomain}")
        print(f"Live URL: https://{args.name}.{subdomain}.workers.dev")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
