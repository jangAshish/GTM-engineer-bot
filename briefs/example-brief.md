# Example campaign brief (plug and play)

The engine reads a brief as JSON. This page explains the example in [`example-brief.json`](example-brief.json), which uses a made-up product (Tallyfold Expenses) so anyone can run the engine end to end in demo mode. Every field is defined in [`brief-schema.md`](brief-schema.md).

## How to use it
1. Copy `briefs/example-brief.json` to `engine/briefs/example-expenses-demo.json` (keep `demo_mode: "yes"`).
2. Change `brief_id`, the product lines, the kinds of firm, the titles, signals, gates and needs for your campaign.
3. Tell the Conductor: `new brief example-expenses-demo` (or post `brief: example-expenses-demo.json` in the private engine channel).
4. The Conductor adds the brief to tab Brief and ticks; the Researchers and the Enricher work the Steps tab.

## The brief, field by field

| Field | Example value | Why it matters |
|---|---|---|
| `brief_id` | `example-expenses-demo` | Unique name; every tab and database row points back to it. |
| `product` | `tallyfold-expenses` | Short product id. |
| `product_summary` | Approved lines only: what it does, shipped jobs, for whom | The only product claims any bot may use. |
| `kinds` | Professional services (sells services to clients who pay) | The ICP's firm types, read from what the firm sells and who pays. |
| `size_min` / `size_max` | 500 / 5000 staff | Staff band; outside it = drop. |
| `regions` | United Kingdom, United States | Where to look (empty = anywhere). |
| `held_industries` | Public bodies | Industries never taken. |
| `decision_maker_titles` | CFO, Head of Finance Operations | Who the Enricher looks for as the buyer. |
| `user_titles` | Finance Operations Manager, Analyst, Finance Manager | Who the Enricher looks for as the user. |
| `signals` | New buyer (183 days), hiring post (365), announcement (365) | Dated "why now" events, each with `fresh_days`. |
| `gates` | g1 main business = yes; g2 in-house finance team = yes; g3 competitor = no | Yes/no questions a firm must pass. |
| `needs` | Three jobs the product does, still done by hand | Each with `signals` that light it and `anti` signs that park it. |
| `exclusions` | `{"salt_name": "ENGINE_SALT", "domain_hashes": []}` | Salted hashes of domains to skip (existing relationships). Never names. |
| `limits` | 12 queries, 8 per query, 30 candidates, 10 pursue, 2 people per firm | Caps the work and the cost. |
| `demo_mode` | `"yes"` | Made-up people only, named like "Avery (sample)". |
| `created_at` | ISO time | When the brief started. |

## ICP and hypothesis (write these before filling the JSON)
- **ICP:** finance teams at professional-services firms of 500 to 5,000 staff that chase receipts and approvals by email.
- **Hypothesis:** firms that just hired a new finance leader, are hiring finance-operations staff, or announced a merger are most likely to fix expense work now.
- **Messaging claims allowed:** only the shipped jobs in `product_summary`. No customer names, no invented numbers.
- **Persona titles:** buyers = `decision_maker_titles`; users = `user_titles`.

## Demo vs live guardrails
- **Demo mode (`demo_mode: "yes"`, the default):** every person is made up and marked `(sample)`; profile checks answer "unclear"; the Outreacher makes drafts only; the Simulated prospect plays accepts and replies.
- **Live mode (`demo_mode: "no"`):** real people may be researched from public pages, but nothing is sent to a real buyer without the owner's explicit approval, and anything on linkedin.com waits for a person's yes.
