# Distribution & payments (Day 7)

**Rule: GitHub Marketplace is for free trials and discovery only. No selling there. All payments happen on Whop.**

## 1. GitHub Marketplace — free trial / discovery only

- [ ] Create the public repo `pr-guard` with `LICENSE` (MIT), `SECURITY.md`, `README.md`, `action.yml`, `pr-guard`, `fixtures/risky-pr.diff`, and `.github/workflows/pr-guard.yml`.
- [ ] Tag `v1.0.0` (`git tag v1.0.0 && git push origin v1.0.0`); reference the Action by tag or commit SHA, never `@main`.
- [ ] Repo → Settings → Actions → **Marketplace listing** → "Publish this action to the GitHub Marketplace".
- [ ] Category: **Security** (secondary: Continuous integration). Include the 6-check list and a real screenshot of check output.
- [ ] **Do NOT add a paid Marketplace plan, financial onboarding, or Marketplace billing webhooks.** Anyone who wants the full setup or a manual audit goes from the free Action/README to the Whop checkout link.
- [ ] No org verification or $500 payout threshold is needed for a free listing.

## 2. Whop — the only checkout

- [ ] In Whop Dashboard → **Checkout links** → **Create checkout link**: pick your $199 audit+setup product (one-time) and $49/mo team product (recurring), and **Copy direct link** for each. Use the exact URLs Whop provides, not constructed URLs ([Whop docs](https://whop.com/blog/create-checkout-links-whop/)).
- [ ] Set the main button link:
  ```bash
  python3 engine/pipeline.py --set-checkout 'https://your-copied-whop-checkout-link'
  ```
- [ ] Redeploy `site/index.html` to Cloudflare (see `deploy/cloudflare-worker.js` + `deploy/deploy-cloudflare.py`) and test the button in a private browser window.
- [ ] After a Whop purchase, send the audit/setup via email (Gmail app password is available for sending reports) or deliver inside the Whop product.

## 3. Cloudflare — live landing page + scan API

The Worker serves the landing page at `/` and exposes `POST /api/scan` (JSON `{diff: "..."}` → 6-check report). Deploy with `CLOUDFLARE_API_TOKEN` from the session creds:

```bash
python3 deploy/deploy-cloudflare.py
```
