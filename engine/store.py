#!/usr/bin/env python3
"""Shared local state for the 7-day engine (no external services)."""

from __future__ import annotations

import csv
import json
import os
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
STATE_PATH = os.path.join(DATA, "state.json")
LEADS_JSON = os.path.join(DATA, "leads.json")
LEADS_CSV = os.path.join(DATA, "leads.csv")

STATUS_FOR_EVENT = {
    "reply": "replied",
    "offer": "offered",
    "audit": "audited",
    "paid": "paid",
    "referral_given": "referral",
    "declined": "declined",
}


def ensure_data():
    os.makedirs(DATA, exist_ok=True)


def load_state() -> dict:
    ensure_data()
    if os.path.exists(STATE_PATH):
        try:
            return json.load(open(STATE_PATH, encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "events": []}


def save_state(state: dict):
    ensure_data()
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


def get_leads() -> list[dict]:
    if not os.path.exists(LEADS_JSON):
        return []
    return json.load(open(LEADS_JSON, encoding="utf-8"))


def get_lead(lead_id: str) -> dict | None:
    return next((l for l in get_leads() if l["id"].upper() == lead_id.upper()), None)


def sync_lead_status(lead_id: str, status: str, note: str = ""):
    leads = get_leads()
    for l in leads:
        if l["id"] == lead_id:
            l["status"] = status
            if note:
                l["notes"] = (l.get("notes", "") + f" | {note}").strip(" |")
    if not os.path.exists(LEADS_JSON):
        return
    with open(LEADS_JSON, "w", encoding="utf-8") as f:
        json.dump(leads, f, indent=2)
    if os.path.exists(LEADS_CSV):
        by_id = {l["id"]: l for l in leads}
        with open(LEADS_CSV, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
            cols = list(rows[0].keys()) if rows else []
        for r in rows:
            l = by_id.get(r["id"])
            if l:
                r["status"] = l["status"]
                r["notes"] = l.get("notes", "")
        if cols:
            with open(LEADS_CSV, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=cols)
                w.writeheader()
                w.writerows(rows)


def log_event(event_type: str, lead_id: str = "", **fields) -> dict:
    state = load_state()
    ev = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
          "type": event_type, "lead_id": lead_id.upper() if lead_id else "", **fields}
    state["events"].append(ev)
    save_state(state)
    if lead_id and event_type in STATUS_FOR_EVENT:
        sync_lead_status(lead_id.upper(), STATUS_FOR_EVENT[event_type], fields.get("note", ""))
    return ev


def funnel() -> dict:
    leads = get_leads()
    counts = {}
    for l in leads:
        counts[l.get("status", "new")] = counts.get(l.get("status", "new"), 0) + 1
    events = load_state().get("events", [])
    return {
        "leads_total": len(leads),
        "by_status": counts,
        "events_total": len(events),
        "replies": sum(1 for e in events if e["type"] == "reply"),
        "audits_delivered": sum(1 for e in events if e["type"] == "audit"),
        "paid": sum(1 for e in events if e["type"] == "paid"),
        "referrals": sum(1 for e in events if e["type"] == "referral_given"),
    }
