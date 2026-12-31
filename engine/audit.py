#!/usr/bin/env python3
"""Deliver the manual 20-PR audit (Days 4-5) using pr-guard.

Two modes:
  --repo owner/repo --prs 20   Live audit of a public GitHub repo
  --diff path/to/pr.diff       Offline audit of a saved diff (e.g. private repo)
"""

from __future__ import annotations

import argparse
import importlib.machinery
import importlib.util
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import store  # noqa: E402

ROOT = store.ROOT
GUARD = os.path.join(ROOT, "pr-guard")

_loader = importlib.machinery.SourceFileLoader("pr_guard", GUARD)
_spec = importlib.util.spec_from_loader("pr_guard", _loader)
pg = importlib.util.module_from_spec(_spec)
sys.modules["pr_guard"] = pg
_loader.exec_module(pg)


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate a manual PR risk audit for a lead")
    ap.add_argument("--lead", required=True, help="Lead ID from leads.csv, e.g. L001")
    ap.add_argument("--repo", help="owner/repo (public GitHub repo)")
    ap.add_argument("--diff", help="Path to a saved unified diff (for private repos)")
    ap.add_argument("--prs", type=int, default=20)
    args = ap.parse_args()

    lead = store.get_lead(args.lead)
    if not lead:
        print(f"Unknown lead {args.lead}", file=sys.stderr)
        return 1
    if not args.repo and not args.diff:
        print("Provide --repo owner/repo or --diff path/to.diff", file=sys.stderr)
        return 1

    out_dir = os.path.join(store.DATA, "audits")
    os.makedirs(out_dir, exist_ok=True)
    slug = (args.repo or "diff").replace("/", "-")
    out_path = os.path.join(out_dir, f"{args.lead.upper()}-{slug}.md")

    if args.diff:
        rep = pg.scan(open(args.diff, encoding="utf-8").read())
        counts = {c: 0 for c, _ in pg.CHECKS}
        for f in rep["findings"]:
            counts[f["rule"]] = counts.get(f["rule"], 0) + 1
        lines = [f"# PR Risk Audit — {lead.get('context', args.lead)}", "",
                 f"**Scope:** saved diff `{os.path.basename(args.diff)}` · "
                 f"**Date:** {rep['scanned_at'][:10]}", "",
                 "| Check | Findings |", "|-------|----------|"]
        lines += [f"| `{c}` | {counts[c]} |" for c, _ in pg.CHECKS]
        lines += ["", "## Findings", ""]
        lines += [f"- **[{f['severity'].upper()}] `{f['rule']}`** — `{f['file']}"
                  + (f":{f['line']}" if f["line"] else "") + f"\n  - {f['evidence']}\n  - Fix: {f['recommendation']}"
                  for f in rep["findings"]]
        lines += ["", "---", "_Prepared with pr-guard. Want this on every PR automatically? Reply and I'll set it up._", ""]
        body = "\n".join(lines)
    else:
        cmd = [sys.executable, GUARD, "audit", "--repo", args.repo, "--prs", str(args.prs)]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            print(res.stderr, file=sys.stderr)
            return 1
        body = res.stdout

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(body)
    store.log_event("audit", args.lead, repo=args.repo or "", report=out_path)

    print(f"Audit ready -> {out_path}\n")
    print("--- Send this with the report pasted below ---")
    print(f"Hey @{lead['author']}, here's the audit I promised on "
          f"{args.repo or lead.get('context', 'your repo')}. "
          "It's free to keep — no strings. If you want the automated GitHub Action "
          "running these 6 checks on every PR, I can wire it up this week ($199 one-time "
          "setup, or $49/mo with custom rules for your stack). Either way, who else do "
          "you know who's dealing with reviewing AI-generated PRs?")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
