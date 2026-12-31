# 90-second Loom script (Day 2)

Record this on screen with `site/index.html` open. Keep your face in the corner for 2 seconds at the start, then full screen. I can't record the video for you, but this is the exact click-through and word-for-word script.

| Time | On screen | Say |
|------|-----------|-----|
| 0:00–0:08 | Hero | "40% of pull requests on GitHub now start with an AI agent's draft. The bottleneck moved from writing code to reviewing it. This is pr-guard." |
| 0:08–0:20 | Checks grid | "Six deterministic checks, no LLM required: secret leaks, permission creep, dependency jumps, CI workflow risks, oversized blast radius, and missing tests. Secrets are redacted in every report so posting it on a PR can't leak them again." |
| 0:20–0:30 | Click **Load risky sample (18 files)** | "Here's a realistic agent-written PR: a deploy workflow, a .env file, an IAM policy, a major Stripe bump, and no tests." |
| 0:30–0:45 | Click **Scan diff**; scroll checklist | "Watch all six checks fail in under a second. Critical: `pull_request_target` with shell interpolation — that's a textbook Actions injection. Another critical: a Stripe-style key and an AWS key in `.env.production` — redacted right here in the report." |
| 0:45–1:00 | Scroll findings | "High: `permissions: write-all`, wildcard IAM `Action: *`, `chmod 777`, a major version jump from Stripe v2 to v3, and it deletes `src/security/rate_limit.py`." |
| 1:00–1:12 | Click **Copy PR comment** | "One click copies that entire report as a Markdown PR comment. It also works as a GitHub Action that runs on every PR and gates merges at your chosen severity." |
| 1:12–1:25 | Pricing section | "The CLI and Action are free and MIT licensed. This week I'm taking five teams for a manual audit of their last 20 merged PRs with a written file-and-line report — $199 including the automated setup, and free if the audit isn't useful." |
| 1:25–1:30 | Buy button / repo link | "Link's below. Thanks." |

**Recording checklist**
- [ ] Run `./pr-guard demo` once on terminal so you can show the real CLI output for 3 seconds if you want.
- [ ] Confirm your Whop direct checkout link is set (`python3 engine/pipeline.py --set-checkout 'https://...'`) and live before recording (a dead buy button kills conversion).
- [ ] Host the page at a real URL (GitHub Pages is fine) — don't send people a raw file path.
- [ ] Upload Loom, set thumbnail to the findings list, paste link at top of `README.md`.
