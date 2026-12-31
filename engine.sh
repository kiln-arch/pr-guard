#!/usr/bin/env bash
# 7-day execution engine for pr-guard. Run from this directory.
set -euo pipefail
cd "$(dirname "$0")"
PY=python3

die() { echo "ERROR: $*" >&2; exit 1; }
step() { echo; echo "==> $*"; }

case "${1:-status}" in
  day1)
    step "Day 1 — CLI + GitHub Action"
    $PY -m unittest discover -s tests -v
    ./pr-guard checks
    ./pr-guard demo | head -12
    echo "TODO (human): create the GitHub repo, push, and enable .github/workflows/pr-guard.yml"
    ;;
  day2)
    step "Day 2 — README, live demo, Loom, checkout"
    echo "Landing page: site/index.html"
    echo "Loom script:  docs/loom-script.md (record a 90s video yourself)"
    echo "Set checkout: $PY engine/pipeline.py --set-checkout 'https://...'"
    echo "TODO (human): publish site/index.html on GitHub Pages, record Loom, add link to README"
    ;;
  day3)
    step "Day 3 — Find 30 named leads from public pain"
    $PY engine/leads.py --limit 30 ${LEADS_REFRESH:+--refresh}
    step "Top 10 by score"
    $PY -c "import json; [print(f\"{l['id']} [{l['score']}] @{l['author']} ({l['source']}) {l['title'][:72]}\") for l in json.load(open('data/leads.json'))[:10]]"
    echo "TODO (human): read data/leads.csv evidence column, reply helpfully in the actual threads (no pitch)"
    ;;
  day4)
    step "Day 4 — Personalized 1:1 outreach drafts"
    $PY engine/outreach.py --draft 5 --out data/outreach/drafts.md
    echo "Drafts: data/outreach/drafts.md"
    echo "TODO (human): send max 5, only to leads where you replied helpfully first"
    ;;
  day5)
    step "Day 5 — Deliver 5 manual 20-PR audits"
    echo "For each engaged lead, run:"
    echo "  ./engine.sh audit L001 owner/repo 20"
    echo "Then log: $PY engine/outreach.py --log audit L001"
    ;;
  audit)
    LEAD="${2:?usage: ./engine.sh audit L001 owner/repo [20]}"
    REPO="${3:?usage: ./engine.sh audit L001 owner/repo [20]}"
    PRS="${4:-20}"
    $PY engine/audit.py --lead "$LEAD" --repo "$REPO" --prs "$PRS"
    ;;
  day6)
    step "Day 6 — Convert audits + ask for one referral each"
    echo "Log each real outcome:"
    echo "  $PY engine/outreach.py --log paid L001 --note '\$199 setup'"
    echo "  $PY engine/outreach.py --log declined L002 --note 'no budget'"
    echo "  $PY engine/outreach.py --log referral_given L001 --note 'introduced @x'"
    $PY engine/pipeline.py --status
    ;;
  day7)
    step "Day 7 — Publish free Action + anonymized write-up"
    $PY engine/stats.py
    echo "Publishing checklist: docs/marketplace.md"
    echo "Write-up draft: docs/writeup-draft.md (publish only with real numbers)"
    ;;
  demo)
    ./pr-guard demo
    ;;
  status)
    $PY engine/pipeline.py --status
    ;;
  *)
    echo "Usage: ./engine.sh {day1|day2|day3|day4|day5|day6|day7|audit LEAD REPO [PRS]|demo|status}" >&2
    exit 1
    ;;
esac
