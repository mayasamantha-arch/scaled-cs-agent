# Scaled CS Agent

An AI agent for scaled Customer Success. It reads a book of business, scores account health, drafts the right outreach for each account, and hands the accounts that really need a person to a human CSM, with a short brief.

All data in this project is **simulated**. Companies, people and numbers are fictional.

## The problem

A scaled CSM can own hundreds of accounts. Nobody can contact all of them personally, so risk is often spotted too late, at renewal time. The aim is simple: **let AI handle the volume, and spend human time where the signals say it matters.**

## Live demo

Open `index.html` (or the GitHub Pages link) and press **Run agent** to watch the agent work account by account: it reads the signals, scores health rule by rule, runs the human-touch checks, then drafts the email or writes the handover brief for a CSM. Use the filter to see only the accounts it sends to a human.

## How it works

1. **Read:** `data/accounts.csv` holds 300 simulated accounts across EMEA, with licences bought and deployed, usage trend, support tickets, NPS, email sentiment, champion changes and renewal dates.
2. **Decide:** each account gets an explainable health score (0 to 100), a segment (Expansion, Healthy, Watch, At risk) and a next action (deployment push, re-engagement, renewal prep, expansion offer, support recovery or adoption tips).
3. **Triage:** clear rules decide when a human must step in: at risk close to renewal, high value and not healthy, the champion has left, open P1 tickets with negative sentiment, or a large expansion opportunity.
4. **Act:** for agent-owned accounts it drafts the email. For human-owned accounts it writes a handover brief for the CSM.

Without an API key, the agent uses built-in templates. With an Anthropic API key, Claude writes personalised emails and briefs.

## Results on the simulated book

| | Accounts |
| --- | --- |
| Processed | 300 |
| Handled by the agent | 208 |
| Handed to a human CSM | 92 |

The data includes an answer key (`planted_pattern`), so you can check what the agent caught. For example, every account where the champion left, and every account with open P1 tickets and negative sentiment, went to a human.

## Run it

```bash
pip install -r requirements.txt
python generate_data.py      # creates data/accounts.csv
python agent.py              # creates output/agent_results.csv and output/human_handover.md
```

To let Claude write the emails, set your key first:

```bash
export ANTHROPIC_API_KEY=your-key-here
python agent.py
```

Never commit your API key to GitHub.

## Files

| File | What it is |
| --- | --- |
| `generate_data.py` | Creates the simulated book of business with planted patterns |
| `agent.py` | Health scoring, segmentation, triage, emails and handover briefs |
| `data/accounts.csv` | 300 simulated accounts |
| `output/agent_results.csv` | The agent's decision for every account |
| `output/human_handover.md` | Briefs for the accounts that need a human |
| `index.html` | Live demo page that shows the agent working, account by account |
| `build_demo.py`, `demo_template.html` | Rebuild the demo page from the data |

## What I would add next

- Learning from outcomes: which emails got replies, which risks turned into churn.
- Sentiment read directly from emails and support tickets.
- Connecting to a real CRM or customer success platform (for example Salesforce or Gainsight) through an API.

## About

Built by Samantha Bernardis, Customer Success Manager, to show how AI agents and humans can work together in scaled customer success.
