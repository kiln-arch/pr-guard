#!/usr/bin/env python3
"""Deploy the pr-guard landing page to Cloudflare Pages (Direct Upload API).

Requires `pip install blake3` (Pages asset hashes are blake3(base64(bytes)+ext)[:32]).
Gives a live https://<project>.pages.dev URL without a workers.dev subdomain.
Reads CLOUDFLARE_API_TOKEN or --creds <file>; never prints any credential.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import urllib.error
import urllib.request

import blake3

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site", "index.html")
API = "https://api.cloudflare.com/client/v4"
DEFAULT_CREDS = ""  # optional local path to a creds file; CLOUDFLARE_API_TOKEN preferred


def get_token(path: str) -> str:
    if os.environ.get("CLOUDFLARE_API_TOKEN"):
        return os.environ["CLOUDFLARE_API_TOKEN"].strip()
    if path and os.path.exists(path):
        m = re.search(r"cfut_[A-Za-z0-9_]+", open(path, encoding="utf-8").read())
        if m:
            return m.group(0)
    raise SystemExit("No Cloudflare token found")


def req_json(method: str, url: str, body=None, token: str = "", content_type="application/json"):
    data = body if isinstance(body, bytes) else (json.dumps(body).encode() if body is not None else None)
    headers = {"Content-Type": content_type}
    if token:
        headers["Authorization"] = "Bearer " + token
    r = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(r, timeout=60) as resp:
            return resp.status, json.load(resp)
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(raw)
        except json.JSONDecodeError:
            return e.code, {"raw": raw[:400]}


def cf_hash(data: bytes, path: str) -> str:
    ext = os.path.splitext(path)[1].lstrip(".")
    return blake3.blake3(base64.b64encode(data) + ext.encode("ascii")).hexdigest()[:32]


def main() -> int:
    ap = argparse.ArgumentParser(description="Deploy landing page to Cloudflare Pages")
    ap.add_argument("--creds", default=DEFAULT_CREDS if os.path.exists(DEFAULT_CREDS) else "")
    ap.add_argument("--account-id", default="")
    ap.add_argument("--project", default="pr-guard")
    ap.add_argument("--checkout-url", default="", help="Whop direct checkout link to bake into index.html")
    args = ap.parse_args()
    tok = get_token(args.creds)
    if not args.account_id:
        s, d = req_json("GET", f"{API}/accounts", token=tok)
        acct = d["result"][0]["id"]
    else:
        acct = args.account_id

    s, proj = req_json("GET", f"{API}/accounts/{acct}/pages/projects/{args.project}", token=tok)
    if s == 404:
        s, proj = req_json("POST", f"{API}/accounts/{acct}/pages/projects",
                           {"name": args.project, "production_branch": "main"}, tok)
        if s not in (200, 201):
            print(f"Project create failed: {proj}", file=sys.stderr)
            return 1

    html = open(SITE, encoding="utf-8").read()
    if args.checkout_url:
        html, n = re.subn(r'^const CHECKOUT_URL = "[^"]*";',
                          'const CHECKOUT_URL = "' + args.checkout_url.replace("\\", "\\\\").replace('"', '\\"') + '";',
                          html, count=1, flags=re.M)
        if not n:
            raise SystemExit("Could not set CHECKOUT_URL")
    data = html.encode("utf-8")
    rel = "/index.html"
    h = cf_hash(data, rel)
    manifest = {rel: h}

    s, jwt = req_json("GET", f"{API}/accounts/{acct}/pages/projects/{args.project}/upload-token", None, tok)
    if s != 200:
        print(f"upload-token failed ({s}): {jwt}", file=sys.stderr)
        return 1
    upload_jwt = jwt["result"]["jwt"] if isinstance(jwt["result"], dict) else jwt["result"]

    assets = API + "/pages/assets"
    s, missing = req_json("POST", assets + "/check-missing", {"hashes": [h]}, upload_jwt)
    if s != 200:
        print(f"check-missing failed ({s}): {missing}", file=sys.stderr)
        return 1
    payload = [{"key": h, "value": base64.b64encode(data).decode(),
                "metadata": {"contentType": "text/html; charset=utf-8"}, "base64": True}]
    s, up = req_json("POST", assets + "/upload", payload, upload_jwt)
    if s != 200:
        print(f"asset upload failed ({s}): {up}", file=sys.stderr)
        return 1
    s, _ = req_json("POST", assets + "/upsert-hashes", {"hashes": [h]}, upload_jwt)
    if s != 200:
        print(f"upsert-hashes failed ({s})", file=sys.stderr)
        return 1

    # Pages Advanced Mode: _worker.js adds POST /api/scan without a workers.dev subdomain.
    site_js = re.findall(r"<script>(.*?)</script>", html, re.S)[0]
    scanner = site_js[site_js.index("const CHECKS = ["):site_js.index("let lastReportMd")]
    worker_tpl = open(os.path.join(ROOT, "deploy", "pages-worker-template.js"), encoding="utf-8").read()
    worker_js = (scanner + "\n\n" + worker_tpl).encode("utf-8")

    boundary = "----prguard" + os.urandom(8).hex()
    body = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"manifest\"\r\n\r\n"
        + json.dumps(manifest, separators=(",", ":")) + "\r\n"
        + f"--{boundary}\r\nContent-Disposition: form-data; name=\"branch\"\r\n\r\nmain\r\n"
        + f"--{boundary}\r\nContent-Disposition: form-data; name=\"_worker.js\"; filename=\"_worker.js\"\r\n"
        + "Content-Type: application/javascript\r\n\r\n"
    ).encode() + worker_js + f"\r\n--{boundary}--\r\n".encode()
    s, dep = req_json("POST", f"{API}/accounts/{acct}/pages/projects/{args.project}/deployments",
                      body, tok, content_type=f"multipart/form-data; boundary={boundary}")
    if s not in (200, 201):
        print(f"Deployment failed ({s}): {dep}", file=sys.stderr)
        return 1
    print(f"Project: {proj.get('result', {}).get('domains')}")
    print(f"Deployment: {dep.get('result', {}).get('url')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
