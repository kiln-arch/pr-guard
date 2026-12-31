# 1:1 outreach rules (Days 3–6)

**The rule:** go where the pain is already described, answer helpfully first, pitch never in the first message. Mass cold email is a losing channel for this product: 527 cold emails + 289 follow-ups produced 0 sales in one documented Indie Hackers experiment, and first paying customers overwhelmingly came from 1:1 conversations with people who had already described the problem publicly.

## Where the 30 leads come from

`python3 engine/leads.py --limit 30` pulls recent GitHub issues and Hacker News comments containing pain language about AI code review, secret leaks, CI security, and dependency risk. Every row in `data/leads.csv` has an author, a direct URL, and a verbatim evidence quote. **Read the evidence before messaging** — the scorer is a filter, not a judge.

- Set `GITHUB_TOKEN` for 5,000 search requests/hour (unauthenticated: 10/min, shared IP).
- Work the top 10 by score first. Skip anyone offering their own competing service.
- Cap at **5 offers/day** (`MAX_OFFERS_PER_DAY` in `engine/outreach.py`).

## Channel order

1. **Reply in the exact thread** where they wrote the complaint (GitHub issue or HN comment). Reference one specific sentence they wrote. No link in the first reply unless they ask.
2. If they engage (reply, upvote, "tell me more"), send the short offer DM/email from `engine/outreach.py --draft N`.
3. Deliver the audit **before** asking for money. Free if it's not useful; $199 if they want the automated setup. This removes the trust barrier for an unknown solo dev.
4. After delivery, ask two questions: "Want the Action wired up?" and "Who else do you know dealing with this?"

## Logging outcomes

```bash
python3 engine/outreach.py --log reply L001
python3 engine/outreach.py --log offer L001 --note "sent audit offer"
python3 engine/audit.py --lead L001 --repo owner/repo --prs 20
python3 engine/outreach.py --log paid L001 --note "$199 setup via Dodo"
python3 engine/outreach.py --log referral_given L001 --note "introduced to @someone"
python3 engine/stats.py
```

`data/state.json` is your CRM. `python3 engine.sh status` shows the funnel.
