#!/usr/bin/env python3
"""Pipeline dashboard + checkout configuration."""

from __future__ import annotations

import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import store  # noqa: E402

SITE = os.path.join(store.ROOT, "site", "index.html")


def set_checkout(url: str) -> bool:
    text = open(SITE, encoding="utf-8").read()
    new, n = re.subn(r'^const CHECKOUT_URL = "[^"]*";',
                     'const CHECKOUT_URL = "' + url.replace("\\", "\\\\").replace('"', '\\"') + '";',
                     text, count=1, flags=re.M)
    if not n:
        return False
    open(SITE, "w", encoding="utf-8").write(new)
    return True


def status() -> str:
    f = store.funnel()
    s = f["by_status"]
    lines = [
        "=== pr-guard 7-day pipeline ===",
        f"Leads discovered: {f['leads_total']}  (new {s.get('new',0)}, replied {s.get('replied',0)}, "
        f"offered {s.get('offered',0)}, audited {s.get('audited',0)}, paid {s.get('paid',0)}, "
        f"referral {s.get('referral',0)}, declined {s.get('declined',0)})",
        f"Replies: {f['replies']} · Audits delivered: {f['audits_delivered']} · "
        f"Paid: {f['paid']} · Referrals: {f['referrals']}",
        "",
    ]
    if f["leads_total"] == 0:
        lines.append("Next: ./engine.sh day3   (find 30 named leads)")
    elif f["replies"] == 0:
        lines.append("Next: ./engine.sh day4   (draft 1:1 replies from the evidence quotes)")
    elif f["audits_delivered"] < 5:
        lines.append("Next: ./engine.sh day5   (deliver manual audits, then log paid/declined)")
    elif f["paid"] == 0:
        lines.append("Next: ask each audited lead for the $199 setup + one referral")
    else:
        lines.append("Next: ./engine.sh day7   (publish free Action + anonymized write-up)")
    checkout = re.search(r'^const CHECKOUT_URL = "([^"]*)";', open(SITE, encoding="utf-8").read(), re.M)
    lines.append("Whop checkout URL: " + (checkout.group(1) or "NOT SET — run: python3 engine/pipeline.py --set-checkout <whop-link>"))
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="Pipeline dashboard")
    ap.add_argument("--set-checkout", metavar="URL", help="Write your Dodo/Whop checkout URL into site/index.html")
    ap.add_argument("--status", action="store_true")
    args = ap.parse_args()
    if args.set_checkout:
        if set_checkout(args.set_checkout):
            print(f"Checkout URL set in {SITE}")
            return 0
        print("Could not find CHECKOUT_URL in site/index.html", file=sys.stderr)
        return 1
    print(status())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
