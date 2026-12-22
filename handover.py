"""
Handover routing for the Scaled CS Agent (simulated).

When the agent decides an account needs a human, this module:
1. assigns it to the right CSM by region and language, balancing the load,
2. writes the handover email to that CSM,
3. "sends" it (auto mode) or keeps it as a draft for review (review mode),
4. simulates what happens next: opened, acknowledged, reminder after 2 days,
   escalation to the CS Manager after 4 days.

Everything is simulated. No real emails are sent, and every address uses
example.com, a domain reserved for examples.
"""

import random
from datetime import datetime, timedelta

SLA_DAYS = 2          # a CSM should acknowledge a handover within 2 days
ESCALATE_DAYS = 4     # no acknowledgement after 4 days: escalate to the CS Manager

CSM_TEAM = [
    {"name": "Giulia Ferri", "email": "giulia.ferri@example.com", "regions": ["Southern Europe"],
     "languages": ["Italian", "Spanish", "English"]},
    {"name": "Tomás Ribeiro", "email": "tomas.ribeiro@example.com", "regions": ["Southern Europe"],
     "languages": ["Spanish", "Portuguese", "English"]},
    {"name": "Aoife Byrne", "email": "aoife.byrne@example.com", "regions": ["UK & Ireland"],
     "languages": ["English"]},
    {"name": "Lukas Weber", "email": "lukas.weber@example.com", "regions": ["DACH"],
     "languages": ["German", "English"]},
    {"name": "Freja Lindqvist", "email": "freja.lindqvist@example.com", "regions": ["Nordics"],
     "languages": ["Swedish", "Danish", "Norwegian", "English"]},
    {"name": "Omar Haddad", "email": "omar.haddad@example.com", "regions": ["Middle East"],
     "languages": ["Arabic", "English"]},
]
CS_MANAGER = {"name": "Claire Morgan", "email": "claire.morgan@example.com",
              "role": "CS Manager (escalations, all regions)"}

COUNTRY_LANGUAGE = {
    "Italy": "Italian", "Spain": "Spanish", "Portugal": "Portuguese",
    "United Kingdom": "English", "Ireland": "English",
    "Germany": "German", "Austria": "German", "Switzerland": "German",
    "Sweden": "Swedish", "Denmark": "Danish", "Norway": "Norwegian", "Finland": "English",
    "UAE": "Arabic", "Saudi Arabia": "Arabic", "Egypt": "Arabic",
}


class Router:
    def __init__(self):
        self.load = {c["email"]: 0 for c in CSM_TEAM}

    def assign(self, account):
        """Pick a CSM who covers the region; prefer one who speaks the customer's
        language; among those, the one with the fewest open handovers."""
        in_region = [c for c in CSM_TEAM if account["region"] in c["regions"]]
        language = COUNTRY_LANGUAGE.get(account["country"], "English")
        speakers = [c for c in in_region if language in c["languages"]]
        pool = speakers or in_region or CSM_TEAM
        csm = min(pool, key=lambda c: self.load[c["email"]])
        self.load[csm["email"]] += 1
        return csm, language


def handover_email(account, csm, score, segment, reasons, action):
    first = csm["name"].split()[0]
    subject = f"Handover: {account['company_name']} – {reasons[0]}"
    body = (
        f"Hi {first},\n\n"
        f"The CS agent is handing {account['company_name']} ({account['country']}, "
        f"{account['channel']}) over to you.\n\n"
        f"Situation: {account['product']}, ARR EUR {account['arr_eur']:,}. "
        f"Health {score}/100, segment {segment}.\n"
        f"Why a human: {'; '.join(reasons)}.\n"
        f"Renewal: {account['renewal_date']} (in {account['days_to_renewal']} days).\n"
        f"Suggested first step: call the account within 5 working days; "
        f"angle: {action.lower()}.\n\n"
        f"Please acknowledge within {SLA_DAYS} days.\n"
        f"[Acknowledge handover]\n\n"
        f"– Scaled CS Agent (simulated)"
    )
    return subject, body


def simulate_follow_up(account_id, sent_at):
    """Deterministic simulation of what the CSM does after the email is sent."""
    rng = random.Random(account_id)
    roll = rng.random()
    events = [("Sent", sent_at)]
    opened = sent_at + timedelta(hours=rng.randint(1, 20))
    events.append(("Opened", opened))
    if roll < 0.70:                                   # acknowledged within the SLA
        events.append(("Acknowledged", opened + timedelta(hours=rng.randint(1, 20))))
        status, within_sla = "Acknowledged", True
    elif roll < 0.87:                                 # needed a reminder
        events.append(("Reminder sent", sent_at + timedelta(days=SLA_DAYS)))
        events.append(("Acknowledged", sent_at + timedelta(days=SLA_DAYS, hours=rng.randint(2, 30))))
        status, within_sla = "Acknowledged after reminder", False
    else:                                             # nobody picked it up
        events.append(("Reminder sent", sent_at + timedelta(days=SLA_DAYS)))
        events.append((f"Escalated to {CS_MANAGER['name']}", sent_at + timedelta(days=ESCALATE_DAYS)))
        status, within_sla = "Escalated", False
    return status, within_sla, events


def run_handovers(handovers, auto_send=True, start=datetime(2026, 12, 21, 9, 0)):
    """handovers: list of (account, score, segment, reasons, action).
    Returns the outbox rows and the full emails."""
    router = Router()
    outbox, emails = [], []
    for n, (a, score, seg, reasons, action) in enumerate(handovers):
        csm, language = router.assign(a)
        subject, body = handover_email(a, csm, score, seg, reasons, action)
        sent_at = start + timedelta(minutes=2 * n)
        if auto_send:
            status, within_sla, events = simulate_follow_up(a["account_id"], sent_at)
        else:
            status, within_sla, events = "Draft (waiting for review)", None, []
        outbox.append({
            "account_id": a["account_id"], "company_name": a["company_name"],
            "region": a["region"], "customer_language": language, "arr_eur": a["arr_eur"],
            "assigned_csm": csm["name"], "csm_email": csm["email"],
            "subject": subject, "status": status,
            "acknowledged_within_sla": "" if within_sla is None else within_sla,
            "timeline": " | ".join(f"{e} {t:%d %b %H:%M}" for e, t in events),
        })
        emails.append((csm, subject, body, status))
    return outbox, emails, router.load
