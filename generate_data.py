"""
Generate a simulated book of business for a scaled Customer Success team.

All companies, people and numbers are fictional. Patterns are planted on purpose
(falling usage before renewal, champion leaving, low deployment, expansion signals)
so the agent has something realistic to find.

Run:  python generate_data.py
Output: data/accounts.csv
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(42)  # same data every run

N_ACCOUNTS = 300
TODAY = date(2026, 12, 21)

PREFIXES = ["Nova", "Blue", "Alto", "Verde", "Lumen", "Orbit", "Delta", "Kappa", "Terra", "Vela",
            "Nord", "Sole", "Pixel", "Atlas", "Rivo", "Cobalt", "Echo", "Faro", "Gamma", "Helio"]
SUFFIXES = ["Logistics", "Retail", "Health", "Energy", "Foods", "Systems", "Finance", "Labs",
            "Media", "Mobility", "Pharma", "Telecom", "Insurance", "Engineering", "Travel"]
FORMS = ["Ltd", "S.p.A.", "S.L.", "GmbH", "AB", "SAS", "BV"]

REGIONS = {
    "Southern Europe": ["Italy", "Spain", "Portugal"],
    "UK & Ireland": ["United Kingdom", "Ireland"],
    "DACH": ["Germany", "Austria", "Switzerland"],
    "Nordics": ["Sweden", "Denmark", "Norway", "Finland"],
    "Middle East": ["UAE", "Saudi Arabia", "Egypt"],
}
PRODUCTS = ["Backup & Recovery", "Identity Security", "Endpoint Protection", "Data Governance"]
CHANNELS = ["Direct", "Partner / MSP", "Distributor"]
SENTIMENT = ["positive", "neutral", "negative"]


def company_name(used):
    while True:
        name = f"{random.choice(PREFIXES)} {random.choice(SUFFIXES)} {random.choice(FORMS)}"
        if name not in used:
            used.add(name)
            return name


def make_account(i, used):
    region = random.choice(list(REGIONS))
    country = random.choice(REGIONS[region])

    licences = random.choice([25, 50, 100, 150, 250, 500, 1000])
    price_per_licence = random.choice([60, 80, 120, 150])
    arr = licences * price_per_licence

    # Baseline: a reasonably healthy account
    deployed_pct = random.uniform(0.6, 1.0)
    logins_trend = random.uniform(-10, 15)
    tickets = random.randint(0, 6)
    p1 = 0
    nps = random.randint(6, 10)
    sentiment = random.choices(SENTIMENT, weights=[5, 4, 1])[0]
    champion_left = False
    last_contact = random.randint(5, 60)
    days_to_renewal = random.randint(10, 360)

    # Planted patterns
    pattern = random.choices(
        ["healthy", "silent_churn", "champion_left", "low_deployment", "expansion", "support_pain"],
        weights=[45, 12, 8, 15, 12, 8],
    )[0]

    if pattern == "silent_churn":          # usage dropping, nobody talking, renewal close
        logins_trend = random.uniform(-60, -25)
        last_contact = random.randint(75, 200)
        days_to_renewal = random.randint(15, 100)
        nps = random.randint(3, 6)
        sentiment = random.choice(["neutral", "negative"])
    elif pattern == "champion_left":       # main contact gone
        champion_left = True
        logins_trend = random.uniform(-35, -5)
        sentiment = "neutral"
    elif pattern == "low_deployment":      # bought but not rolled out
        deployed_pct = random.uniform(0.1, 0.45)
        logins_trend = random.uniform(-15, 5)
    elif pattern == "expansion":           # fully deployed, growing, happy
        deployed_pct = random.uniform(0.95, 1.0)
        logins_trend = random.uniform(20, 60)
        nps = random.randint(9, 10)
        sentiment = "positive"
    elif pattern == "support_pain":        # lots of tickets, frustration
        tickets = random.randint(12, 30)
        p1 = random.randint(1, 4)
        sentiment = "negative"
        nps = random.randint(2, 6)

    deployed = int(licences * deployed_pct)
    active_users = int(deployed * random.uniform(0.5, 0.95))
    renewal_date = TODAY + timedelta(days=days_to_renewal)

    return {
        "account_id": f"ACC-{1000 + i}",
        "company_name": company_name(used),
        "region": region,
        "country": country,
        "channel": random.choices(CHANNELS, weights=[4, 4, 2])[0],
        "product": random.choice(PRODUCTS),
        "arr_eur": arr,
        "licences_purchased": licences,
        "licences_deployed": deployed,
        "active_users_30d": active_users,
        "logins_trend_90d_pct": round(logins_trend, 1),
        "support_tickets_90d": tickets,
        "open_p1_tickets": p1,
        "nps": nps,
        "last_email_sentiment": sentiment,
        "champion_left": champion_left,
        "days_since_csm_contact": last_contact,
        "renewal_date": renewal_date.isoformat(),
        "days_to_renewal": days_to_renewal,
        "planted_pattern": pattern,  # the "answer key" so you can check the agent
    }


def main():
    used = set()
    rows = [make_account(i, used) for i in range(N_ACCOUNTS)]
    Path("data").mkdir(exist_ok=True)
    with open("data/accounts.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} fictional accounts to data/accounts.csv")


if __name__ == "__main__":
    main()
