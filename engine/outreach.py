#!/usr/bin/env python3
"""Generate personalized 1:1 outreach drafts from real public pain signals.

Deliberately does NOT auto-send. Cold-blast templates get ignored or flagged;
the engine gives you the exact evidence quote and a short, human-sounding note
so you can reply in the thread where the person already described the problem.
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import store  # noqa: E402

MAX_OFFERS_PER_DAY = 5


def first_sentence(text: str, limit: int = 190) -> str:
    s = " ".join((text or "").split())
    cut = next((i for i, ch in enumerate(s) if ch in ".!?" and i > 40), len(s))
    return s[: min(cut + 1, limit)].rstrip(" ,;")


def draft_for(lead: dict) -> str:
    author = lead["author"]
    quote = first_sentence(lead.get("evidence", ""))
    context = lead.get("context", "")
    source = lead.get("source", "")
    repo_hint = f" on `{context}`" if source == "github" and context else ""
    place = "in that thread" if source == "hackernews" else "in that issue"

    return f"""### {lead['id']} — @{author} ({source}, score {lead['score']})
Source: {lead['url']}
Context: {context}

**Step 1 — Reply {place}, no pitch (build trust):**
> Hey @{author} — saw your note{repo_hint}: "{quote}"
> That matches what we keep seeing with agent-written PRs: bigger diffs, secret leaks, and permission creep slipping through review. I put together a small open-source CLI (pr-guard) that checks PR diffs for 6 concrete risks, with secrets redacted in the output. Happy to run it on one of your PRs if that's useful — no strings attached.

**Step 2 — Offer the manual audit (only after they engage, max {MAX_OFFERS_PER_DAY}/day):**
> Wanted to follow up on the PR review problem you described{repo_hint}. I'm taking on 5 teams this week for a manual audit: I'll review your last 20 merged PRs for secret leaks, permission creep, and dependency jumps and send you a written report with file/line findings. Free if it's not useful; $199 if you want me to set up the automated GitHub Action afterwards. Want me to run it on your repo?

**Step 3 — After delivering the audit (conversion + referral):**
> Here's the report. If the automated check on every PR would save you time, I can wire up the Action in ~15 minutes ($199 one-time, or $49/mo with custom rules). And if it's not a fit, no hard feelings — one thing that helps me: who else do you know dealing with reviewing AI-generated PRs?

---
"""


def main() -> int:
    ap = argparse.ArgumentParser(description="Draft personalized 1:1 outreach")
    ap.add_argument("--draft", type=int, default=0, help="Number of 'new' leads to draft")
    ap.add_argument("--lead", help="Draft for one lead ID, e.g. L001")
    ap.add_argument("--out", help="Write drafts to a Markdown file")
    ap.add_argument("--log", choices=["reply", "offer", "paid", "referral_given", "declined"],
                    help="Record a real outcome for a lead")
    ap.add_argument("--note", default="", help="Note to attach to a logged event")
    args = ap.parse_args()
    if args.log:
        if not args.lead:
            print("--log requires --lead L00X", file=sys.stderr)
            return 1
        ev = store.log_event(args.log, args.lead, note=args.note)
        print(f"Logged {ev['type']} for {ev['lead_id']} -> status updated in leads.csv")
        return 0
    leads = store.get_leads()
    if not leads:
        print("No leads found. Run: python3 engine/leads.py --limit 30", file=sys.stderr)
        return 1
    if args.lead:
        selected = [l for l in leads if l["id"].upper() == args.lead.upper()]
    else:
        selected = [l for l in leads if l.get("status") == "new"][: args.draft or MAX_OFFERS_PER_DAY]
    if not selected:
        print("No matching 'new' leads left. Refresh with: python3 engine/leads.py --limit 30 --refresh")
        return 0
    body = "# 1:1 Outreach Drafts\n\n> Read each evidence quote first. Only send to leads where the pain is real. " \
           "Max 5 offers/day. Reply helpfully before mentioning the product.\n\n" + \
           "\n".join(draft_for(l) for l in selected)
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(body)
        print(f"Wrote {len(selected)} drafts -> {args.out}")
    else:
        print(body)
    print("\nAfter sending a real message, log it:")
    print("  python3 engine/outreach.py --log reply L001")
    print("  python3 engine/outreach.py --log paid L001 --note '$199 setup'")
    return 0
