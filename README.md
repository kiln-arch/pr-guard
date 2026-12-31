# pr-guard

**Six concrete checks for agent-written pull requests.** Zero dependencies, one Python file, runs in CI or locally.

- **Live demo:** https://pr-guard-9bs.pages.dev
- **Scan API:** `POST https://pr-guard-9bs.pages.dev/api/scan` with `{"diff": "<unified diff>"}` (browser UA), `GET /api/health`
- **Infrastructure:** Cloudflare Pages (Advanced Mode `_worker.js` + static assets) — no origin server. Redeploy with `pip install blake3 && python3 deploy/deploy-pages.py`.

> 40%+ of PRs on GitHub now start with an AI agent's first draft, and 87% of those change multiple files ([Octoverse 2026](https://blog.github.com/news-insights/octoverse/octoverse-commits-pushes-reach-new-highs-in-2026-as-developers-build-with-agents/)). pr-guard catches the six things that actually hurt teams before they merge.

## The checklist

| # | Check | Catches |
|---|-------|---------|
| 1 | `SECRET_LEAK` | Added AWS/GitHub/OpenAI/Stripe/Slack keys, private keys, hardcoded passwords, `.env` files. **Secret values are redacted in all output.** |
| 2 | `PERMISSION_CREEP` | `write-all`, broad `GITHUB_TOKEN` scopes, wildcard IAM `Action`/`Resource`, `chmod 777`, `sudo`, `0.0.0.0/0`, admin flags |
| 3 | `DEPENDENCY_JUMP` | New dependencies, major version bumps, remote/insecure tarball sources |
| 4 | `CI_WORKFLOW_RISK` | `pull_request_target`, `${{ github.event.* }}` shell injection, mutable `@main` action refs, `curl \| bash` |
| 5 | `BLAST_RADIUS` | >15 files or >400 changed lines, deletion of auth/security/migrations/workflows |
| 6 | `MISSING_TESTS` | ≥20 added source lines with zero test files touched |

## 60-second quickstart

```bash
# Try the bundled risky PR fixture
./pr-guard demo

# Scan any diff (exit code 2 when a finding hits --fail-on)
git diff main...HEAD | ./pr-guard scan --stdin --fail-on high
# (use `./pr-guard scan - --fail-on high` with a pipe)

# Machine-readable output
./pr-guard scan fixtures/risky-pr.diff --format json

# Audit the last 20 merged PRs of a public repo (the manual audit service)
./pr-guard audit --repo vercel/next.js --prs 20 --out audit.md
```

## GitHub Action

```yaml
- uses: actions/checkout@v4
  with: { fetch-depth: 0 }
- uses: actions/setup-python@v5
  with: { python-version: '3.12' }
- uses: your-org/pr-guard@v1
  with:
    base-ref: ${{ github.event.pull_request.base.sha }}
    head-ref: ${{ github.event.pull_request.head.sha }}
    fail-on: high       # critical | high | medium | low | never
    post-comment: 'true'
```

Copy `.github/workflows/pr-guard.yml` into your repo to enable it. On fork PRs, GitHub gives the token read-only permissions, so the scan still runs but commenting is skipped — use `pull_request_target` **only** with a separate trusted job if you need comments on forks (pr-guard will flag unsafe uses of it).

## Pricing / commercial setup

- **Free:** the CLI and public Action, MIT licensed.
- **Paid ($199 one-time / $49–$99 mo):** manual 20-PR audit + automated setup + custom risk rules for your stack.
- **All selling happens on Whop** (`CHECKOUT_URL` in `site/index.html`; set it with `python3 engine/pipeline.py --set-checkout 'https://...'`). **GitHub Marketplace is free-trial / discovery only** — free Action listing, no paid Marketplace plan or billing webhooks. See `docs/marketplace.md`.

## The 7-day engine

```bash
./engine.sh day1   # verify CLI + Action + demo
./engine.sh day2   # landing page + README + Loom script
./engine.sh day3   # find 30 named leads from live public pain signals
./engine.sh day4   # generate personalized 1:1 outreach drafts
./engine.sh day5   # deliver 5 manual PR audits
./engine.sh day6   # conversion + referral tracker
./engine.sh day7   # publish checklist + anonymized stats write-up
./engine.sh status # pipeline dashboard
```
