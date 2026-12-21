"""Build index.html (the live demo page) from data/accounts.csv."""
import csv, json
rows = list(csv.DictReader(open("data/accounts.csv", encoding="utf-8")))
ints = {"arr_eur","licences_purchased","licences_deployed","active_users_30d","support_tickets_90d",
        "open_p1_tickets","nps","days_since_csm_contact","days_to_renewal"}
for r in rows:
    for k in ints: r[k] = int(r[k])
    r["logins_trend_90d_pct"] = float(r["logins_trend_90d_pct"])
    r["champion_left"] = r["champion_left"] == "True"
    r.pop("planted_pattern", None)
html = open("demo_template.html", encoding="utf-8").read().replace("__DATA__", json.dumps(rows, separators=(",", ":")))
open("index.html", "w", encoding="utf-8").write(html)
print("Wrote index.html with", len(rows), "accounts")
