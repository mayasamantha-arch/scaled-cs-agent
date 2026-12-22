"""
Scaled CS Agent: reads the book of business, scores health, decides the next action,
drafts the outreach, and flags the accounts that need a human CSM.

Works in two modes:
- Without an API key: uses built-in email templates (free, runs anywhere).
- With ANTHROPIC_API_KEY set: Claude writes a personalised email and a CSM handover brief.

Run:  python agent.py            (auto-send handovers to the assigned CSM)
      python agent.py --review   (keep handover emails as drafts for review)
Outputs: output/agent_results.csv, output/human_handover.md,
         output/outbox.csv, output/handover_emails.md, output/csm_team.csv
Handover emails are simulated: nothing is really sent.
"""

import csv
import os
import sys
from pathlib import Path

from handover import CS_MANAGER, CSM_TEAM, SLA_DAYS, run_handovers

HUMAN_ARR_THRESHOLD = 30000   # large accounts at risk always get a human
MODEL = "claude-sonnet-5-5"


# ---------- 1. Decide ----------

def health_score(a):
    """0-100. Simple, explainable rules a CS leader can read and adjust."""
    score = 100
    deployment = a["licences_deployed"] / a["licences_purchased"]
    if deployment < 0.5:
        score -= 25
    elif deployment < 0.8:
        score -= 10
    if a["logins_trend_90d_pct"] < -25:
        score -= 25
    elif a["logins_trend_90d_pct"] < -10:
        score -= 10
    if a["open_p1_tickets"] > 0:
        score -= 15
    if a["support_tickets_90d"] > 10:
        score -= 10
    if a["nps"] <= 6:
        score -= 10
    if a["last_email_sentiment"] == "negative":
        score -= 10
    if a["champion_left"]:
        score -= 15
    if a["days_since_csm_contact"] > 90:
        score -= 5
    return max(score, 0)


def segment(a, score):
    if score >= 80 and a["logins_trend_90d_pct"] > 15 and a["nps"] >= 9:
        return "Expansion"
    if score >= 70:
        return "Healthy"
    if score >= 45:
        return "Watch"
    return "At risk"


def human_touch(a, score, seg):
    """Return the reasons a human CSM must step in (empty list = the agent handles it)."""
    reasons = []
    if seg == "At risk" and a["days_to_renewal"] <= 120:
        reasons.append(f"at risk with renewal in {a['days_to_renewal']} days")
    if seg in ("At risk", "Watch") and a["arr_eur"] >= HUMAN_ARR_THRESHOLD:
        reasons.append(f"high value (EUR {a['arr_eur']:,}) and not healthy")
    if a["champion_left"]:
        reasons.append("main champion has left")
    if a["open_p1_tickets"] > 0 and a["last_email_sentiment"] == "negative":
        reasons.append("open P1 tickets and negative sentiment")
    if seg == "Expansion" and a["arr_eur"] >= HUMAN_ARR_THRESHOLD:
        reasons.append("expansion opportunity worth a conversation")
    return reasons


def next_action(a, seg):
    deployment = a["licences_deployed"] / a["licences_purchased"]
    if a["open_p1_tickets"] > 0:
        return "Support recovery"
    if deployment < 0.5:
        return "Deployment push"
    if a["logins_trend_90d_pct"] < -25:
        return "Re-engagement"
    if seg == "Expansion":
        return "Expansion offer"
    if a["days_to_renewal"] <= 90:
        return "Renewal prep"
    return "Adoption tips"


# ---------- 2. Act ----------

TEMPLATES = {
    "Support recovery": "Hi team at {company},\n\nI saw you have open priority tickets with us. I want to make sure they are resolved quickly, so I have flagged them internally. Could we have a 15-minute call this week to agree the next steps?",
    "Deployment push": "Hi team at {company},\n\nYou have {deployed} of {licences} {product} licences live today. Teams that complete the rollout see the full value much sooner. Can I share a short deployment checklist and book a 30-minute session with your admin?",
    "Re-engagement": "Hi team at {company},\n\nWe noticed usage of {product} has dropped recently. Has anything changed on your side? I would be glad to show what's new and help your team get back on track.",
    "Expansion offer": "Hi team at {company},\n\nYour team is getting great results with {product}: usage is up {trend}% in the last 90 days. Would it be useful to talk about covering more users or adding related capabilities?",
    "Renewal prep": "Hi team at {company},\n\nYour renewal is coming up on {renewal}. Before then, I would like to review the value you have seen this year and plan the next one together. Does a short review call suit you?",
    "Adoption tips": "Hi team at {company},\n\nHere are three quick tips to get even more from {product} this quarter. Let me know if you would like a short session for your team.",
}


def template_email(a, action):
    return TEMPLATES[action].format(
        company=a["company_name"],
        deployed=a["licences_deployed"],
        licences=a["licences_purchased"],
        product=a["product"],
        trend=a["logins_trend_90d_pct"],
        renewal=a["renewal_date"],
    )


def claude_text(client, prompt):
    msg = client.messages.create(model=MODEL, max_tokens=400,
                                 messages=[{"role": "user", "content": prompt}])
    return msg.content[0].text.strip()


def draft_email(client, a, action):
    if client is None:
        return template_email(a, action)
    prompt = (
        "You are a Customer Success Manager. Write a short, warm, professional email "
        f"(under 120 words) for this goal: {action}.\nAccount data: {a}\n"
        "Do not invent facts that are not in the data. No subject line."
    )
    return claude_text(client, prompt)


def handover_brief(client, a, score, reasons):
    if client is None:
        return (f"Health {score}/100. Why a human: {'; '.join(reasons)}. "
                f"Renewal {a['renewal_date']}, ARR EUR {a['arr_eur']:,}, channel {a['channel']}. "
                "Suggested first step: call the account within 5 working days.")
    prompt = (
        "Write a 4-line handover brief for a human CSM: situation, risk or opportunity, "
        f"suggested first step, what to bring to the call.\nHealth score: {score}/100. "
        f"Reasons: {reasons}.\nAccount data: {a}"
    )
    return claude_text(client, prompt)


# ---------- 3. Run ----------

def load_accounts(path="data/accounts.csv"):
    ints = {"arr_eur", "licences_purchased", "licences_deployed", "active_users_30d",
            "support_tickets_90d", "open_p1_tickets", "nps", "days_since_csm_contact",
            "days_to_renewal"}
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in ints:
            r[k] = int(r[k])
        r["logins_trend_90d_pct"] = float(r["logins_trend_90d_pct"])
        r["champion_left"] = r["champion_left"] == "True"
    return rows


def main():
    client = None
    if os.environ.get("ANTHROPIC_API_KEY"):
        import anthropic
        client = anthropic.Anthropic()
        print("Mode: Claude writes the emails and briefs")
    else:
        print("Mode: templates (set ANTHROPIC_API_KEY to use Claude)")

    accounts = load_accounts()
    results, handovers = [], []

    for a in accounts:
        score = health_score(a)
        seg = segment(a, score)
        reasons = human_touch(a, score, seg)
        action = next_action(a, seg)
        owner = "Human CSM" if reasons else "Agent"

        email = draft_email(client, a, action) if owner == "Agent" else ""
        if owner == "Human CSM":
            handovers.append((a, score, reasons, handover_brief(client, a, score, reasons), seg, action))

        results.append({
            "account_id": a["account_id"], "company_name": a["company_name"],
            "region": a["region"], "arr_eur": a["arr_eur"], "health_score": score,
            "segment": seg, "next_action": action, "owner": owner,
            "human_reasons": "; ".join(reasons), "assigned_csm": "", "draft_email": email,
            "planted_pattern": a["planted_pattern"],
        })

    # Route every handover to a CSM and "send" the email (simulated)
    auto_send = "--review" not in sys.argv
    outbox, emails, load = run_handovers(
        [(a, score, seg, reasons, action) for a, score, reasons, _, seg, action in handovers],
        auto_send=auto_send)
    csm_by_account = {o["account_id"]: o["assigned_csm"] for o in outbox}
    for r in results:
        r["assigned_csm"] = csm_by_account.get(r["account_id"], "")

    Path("output").mkdir(exist_ok=True)
    write_csv("output/agent_results.csv", results)
    write_csv("output/outbox.csv", outbox)
    write_csv("output/csm_team.csv", [
        {"name": c["name"], "email": c["email"], "regions": ", ".join(c["regions"]),
         "languages": ", ".join(c["languages"]), "open_handovers": load[c["email"]]}
        for c in CSM_TEAM] + [
        {"name": CS_MANAGER["name"], "email": CS_MANAGER["email"], "regions": "All (escalations)",
         "languages": "English", "open_handovers": ""}])

    ordered = sorted(handovers, key=lambda h: (h[1], -h[0]["arr_eur"]))
    with open("output/human_handover.md", "w", encoding="utf-8") as f:
        f.write("# Accounts that need a human CSM\n\n")
        for a, score, reasons, brief, _, _ in ordered:
            f.write(f"## {a['company_name']} ({a['account_id']})\n\n")
            f.write(f"- Health: {score}/100, ARR EUR {a['arr_eur']:,}, renewal {a['renewal_date']}\n")
            f.write(f"- Assigned CSM: {csm_by_account[a['account_id']]}\n")
            f.write(f"- Why: {'; '.join(reasons)}\n\n{brief}\n\n")

    with open("output/handover_emails.md", "w", encoding="utf-8") as f:
        f.write("# Handover emails (simulated: no real emails are sent)\n\n")
        for csm, subject, body, status in emails:
            f.write(f"## {subject}\n\n**To:** {csm['name']} <{csm['email']}>  \n**Status:** {status}\n\n")
            f.write("```\n" + body + "\n```\n\n")

    agent_count = sum(r["owner"] == "Agent" for r in results)
    print(f"{len(results)} accounts processed: {agent_count} handled by the agent, "
          f"{len(handovers)} handed to a human CSM.")
    if auto_send:
        acked = sum(o["acknowledged_within_sla"] is True for o in outbox)
        escalated = sum(o["status"] == "Escalated" for o in outbox)
        print(f"Handover emails sent: {len(outbox)} | acknowledged within {SLA_DAYS} days: "
              f"{acked} ({acked / len(outbox):.0%}) | escalated to {CS_MANAGER['name']}: {escalated}")
    else:
        print(f"Review mode: {len(outbox)} handover emails waiting as drafts.")
    print("See the output/ folder.")


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

if __name__ == "__main__":
    main()
