#!/usr/bin/env python3
"""Find named, reachable leads from public pain signals.

Sources (no fabricated contacts):
  - GitHub Issues search (recent complaints about agent PR review, secrets, Actions)
  - Hacker News Algolia comment search (named commenters describing the pain)

Every lead carries a direct URL and a verbatim evidence quote so outreach can be
genuinely 1:1. Set GITHUB_TOKEN for 5,000 search requests/hour instead of 10/min.
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

PAIN_TERMS = [
    "hard to review", "difficult to review", "drowning", "overwhelm", "noisy",
    "too many", "false positive", "leak", "credential", "api key",
    "vulnerab", "unsafe", "risk", "broken", "broke",
    "supply chain", "injection", "permission", "breaking", "regression",
    "secret scanning", "gitleaks", "code review", "audit", "sloppy", "hallucinat",
    "reviewing", "review ", "security", "pinned", "malicious",
]
AI_TERMS = ["ai", "agent", "claude", "copilot", "cursor", "llm", "generated", "codex", "vibe"]
RELEVANCE_TERMS = [
    "pull request", "pr ", "code review", "review", "secret", "credential",
    "api key", "token", "github action", "workflow", "ci ", "agent",
    "ai-generated", "vibe cod", "security", "supply chain", "permission",
    "dependency", "gitleaks", "merge", "diff",
]
NOISE_TERMS = [
    "who wants to be hired", "who is hiring", "freelance", "seeking work", "for hire",
    "monthly thread", "ask hn: what are you", "show hn:", "ask hn: what is with",
    "ask hn: who", "show hn", "hiring?",
]
BOT_MARKERS = ["[bot]", "dependabot", "renovate", "github-actions", "snyk-bot", "codecov"]
TAG = re.compile(r"<[^>]+>")


def http_json(url: str, token: str | None = None) -> dict:
    headers = {"User-Agent": "pr-guard-engine/0.1", "Accept": "application/json"}
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:200]
        raise RuntimeError(f"HTTP {e.code} for {url.split('?')[0]}: {body}") from e


def clean(text: str | None, limit: int = 360) -> str:
    s = html.unescape(TAG.sub(" ", text or ""))
    return re.sub(r"\s+", " ", s).strip()[:limit]


def age_days(iso: str | None) -> float:
    if not iso:
        return 999
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return (datetime.now(timezone.utc) - dt).days
    except ValueError:
        return 999


def score(text: str, created: str | None, engagement: int = 0, context: str = "") -> int:
    low = (text or "").lower()
    ctx = (context or "").lower()
    if any(n in low or n in ctx for n in NOISE_TERMS):
        return 0
    if not any(t in low for t in RELEVANCE_TERMS):
        return 0
    pts = sum(3 for t in PAIN_TERMS if t in low)
    pts += min(9, 3 * sum(1 for t in AI_TERMS if t in low))
    # Direct product-fit phrases beat generic security chatter
    for phrase, bonus in [("secret scanning", 6), ("gitleaks", 5), ("code review", 4),
                          ("pull request", 3), ("pull_request_target", 6),
                          ("ai-generated", 4), ("agent", 3), ("shell injection", 5),
                          ("pinned", 3), ("hard to review", 5)]:
        if phrase in low:
            pts += bonus
    d = age_days(created)
    if d <= 14:
        pts += 4
    elif d <= 30:
        pts += 2
    elif d <= 60:
        pts += 1
    elif d > 180:
        pts -= 4
    pts += min(3, engagement)
    return max(0, pts)


def github_queries(since: str) -> list[str]:
    return [
        f'is:issue is:open "AI" "code review" "security" created:>{since}',
        f'is:issue is:open "Claude Code" "review" created:>{since}',
        f'is:issue is:open "AI-generated" "pull requests" "review" created:>{since}',
        f'is:issue is:open "leaked" "secret" "pull request" created:>{since}',
        f'is:issue is:open "pull_request_target" created:>{since}',
        f'is:issue is:open "GitHub Actions" "supply chain" created:>{since}',
        f'is:issue is:open "hard to review" "AI" created:>{since}',
        f'is:issue is:open "agent" "PR" "tests" "review" created:>{since}',
    ]


def fetch_github(token: str | None, since: str, per_query: int = 12) -> list[dict]:
    leads: list[dict] = []
    for i, q in enumerate(github_queries(since)):
        url = "https://api.github.com/search/issues?" + urllib.parse.urlencode(
            {"q": q, "sort": "created", "order": "desc", "per_page": per_query})
        try:
            data = http_json(url, token)
        except RuntimeError as e:
            print(f"  ! GitHub query {i+1} skipped: {e}", file=sys.stderr)
            if "403" in str(e):
                print("  ! Set GITHUB_TOKEN to raise the search rate limit.", file=sys.stderr)
                break
            continue
        for it in data.get("items", []):
            author = (it.get("user") or {}).get("login", "")
            if not author or any(b in author.lower() for b in BOT_MARKERS):
                continue
            title = it.get("title", "")
            body = clean(it.get("body", ""))
            evidence = title if len(body) < 80 else f"{title} — {body[:240]}"
            repo = it.get("repository_url", "").rsplit("/", 1)[-1]
            sc = score(evidence, it.get("created_at"),
                       it.get("comments", 0) + it.get("reactions", {}).get("+1", 0), repo)
            if sc <= 0:
                continue
            leads.append({
                "source": "github",
                "author": author,
                "handle_url": f"https://github.com/{author}",
                "url": it.get("html_url", ""),
                "context": repo,
                "title": title,
                "evidence": evidence,
                "created_at": it.get("created_at"),
                "score": sc,
                "query": q,
            })
        if i < len(github_queries(since)) - 1:
            time.sleep(1.2 if not token else 0.3)
    return leads


def fetch_hn(since_epoch: int, per_query: int = 25) -> list[dict]:
    queries = [
        "AI pull requests review", "AI generated code security",
        "code review AI agents", "leaked secrets github",
        "github actions supply chain", "reviewing AI code",
    ]
    leads: list[dict] = []
    for q in queries:
        url = "https://hn.algolia.com/api/v1/search_by_date?" + urllib.parse.urlencode({
            "query": q, "tags": "comment", "hitsPerPage": per_query,
            "numericFilters": f"created_at_i>{since_epoch}",
        })
        try:
            data = http_json(url)
        except RuntimeError as e:
            print(f"  ! HN query '{q}' skipped: {e}", file=sys.stderr)
            continue
        for h in data.get("hits", []):
            author = h.get("author") or ""
            text = clean(h.get("comment_text", ""))
            if not author or len(text) < 60:
                continue
            oid = h.get("objectID")
            story = clean(h.get("story_title", ""), 160)
            sc = score(text, h.get("created_at"), 0, story)
            if sc < 9:
                continue
            leads.append({
                "source": "hackernews",
                "author": author,
                "handle_url": f"https://news.ycombinator.com/user?id={urllib.parse.quote(author)}",
                "url": f"https://news.ycombinator.com/item?id={oid}",
                "context": story[:120],
                "title": story,
                "evidence": text,
                "created_at": h.get("created_at"),
                "score": sc,
                "query": q,
            })
        time.sleep(0.3)
    return leads


def dedupe(leads: list[dict], max_per_query: int = 6) -> list[dict]:
    leads.sort(key=lambda x: -x["score"])
    seen: set[tuple[str, str]] = set()
    per_query: dict[str, int] = {}
    out: list[dict] = []
    for l in leads:
        key = (l["author"].lower(), l["source"])
        if key in seen or per_query.get(l["query"], 0) >= max_per_query:
            continue
        seen.add(key)
        per_query[l["query"]] = per_query.get(l["query"], 0) + 1
        out.append(l)
    return out


def save(leads: list[dict], limit: int, refresh: bool) -> tuple[str, str]:
    os.makedirs(DATA, exist_ok=True)
    csv_path = os.path.join(DATA, "leads.csv")
    json_path = os.path.join(DATA, "leads.json")
    existing: dict[str, dict] = {}
    if refresh and os.path.exists(json_path):
        try:
            for row in json.load(open(json_path)):
                existing[row["url"]] = row
        except (json.JSONDecodeError, OSError):
            pass
    selected = dedupe(leads)[:limit]
    for i, l in enumerate(selected, 1):
        l["id"] = f"L{i:03d}"
        old = existing.get(l["url"])
        l["status"] = old["status"] if old else "new"
        l["notes"] = old.get("notes", "") if old else ""
        l["captured_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    cols = ["id", "source", "author", "handle_url", "url", "context", "title",
            "evidence", "score", "created_at", "query", "status", "notes", "captured_at"]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows([{k: l.get(k, "") for k in cols} for l in selected])
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(selected, f, indent=2)
    return csv_path, json_path


def main() -> int:
    ap = argparse.ArgumentParser(description="Find named leads from public pain signals")
    ap.add_argument("--limit", type=int, default=30)
    ap.add_argument("--days", type=int, default=90)
    ap.add_argument("--refresh", action="store_true", help="Preserve statuses from existing leads.json")
    args = ap.parse_args()
    token = os.environ.get("GITHUB_TOKEN")
    since = (datetime.now(timezone.utc) - timedelta(days=args.days)).date().isoformat()
    since_epoch = int((datetime.now(timezone.utc) - timedelta(days=args.days)).timestamp())
    print(f"Scanning GitHub issues (since {since}) + Hacker News comments...")
    raw = fetch_github(token, since) + fetch_hn(since_epoch)
    print(f"Collected {len(raw)} raw candidates.")
    csv_path, json_path = save(raw, args.limit, args.refresh)
    rows = json.load(open(json_path))
    print(f"Saved {len(rows)} ranked leads -> {csv_path} (and {json_path})")
    if len(rows) < args.limit:
        print(f"Note: only {len(rows)} qualified; set GITHUB_TOKEN or widen --days to reach {args.limit}.")
    for l in rows[:10]:
        print(f"  {l['id']} [{l['score']:>2}] @{l['author']} ({l['source']}) — {l['title'][:70]}")
    if rows:
        print("\nNext: python3 engine/outreach.py --draft 1")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
