---
name: plan
description: >-
  The brief reader. Turns one brief (tab Brief) into 8 to limits.queries web
  search queries, spread over five finders (news, web, jobs, list, partners), so
  that every kind of firm and every why-now signal in the brief gets searched.
  Use once per brief, for the Steps row of type plan.
---
# plan: turn one brief into search queries

## When to use
- A Steps row with `type` = `plan` and `status` = `todo`. There is one per brief. Its `subject` is "" (so its step_id is `plan:`).
- You only write the queries. You do not look for firms yourself: the finders do that, one query each, all at the same time.

## What you get
- The Steps row: `step_id | brief_id | type | subject | status | claimed_by | claimed_at | input | answer | problems | created_at | done_at`
- `input` is JSON text with what you need from the brief: `brief_id`, `product`, `product_summary`, `kinds`, `regions`, `size_min`, `size_max`, `held_industries`, `signals`, `needs`, `max_queries` and `finders`. If a person put the whole brief in instead (on its own or under a `"brief"` key), its `limits.queries` is your `max_queries`. If `input` is empty, read the brief's row in tab Brief (cells that hold lists or objects are JSON text).
- The keys you use:
  - `kinds`: the kinds of firm to find, each with `id`, `label` and `describe`
  - `size_min`, `size_max`: the staff band (turn it into words like "top 100" or "largest"; never put a staff number in a query)
  - `regions`: where the firms must be
  - `held_industries`: never aim a query at these
  - `signals`: the why-now events, each with `id`, `label` and `fresh_days`
  - `max_queries`: the most queries you may write (the brief's `limits.queries`)
  - `product`, `product_summary`: read them to understand who buys; never use them as search words
  - `needs`: not for searching (the need step proves them later)
- A retry: the step_id ends `:retry`, and `input` also holds `"attempt": 2`, `problems` (what the checks found) and `previous_answer`. Fix every problem; keep what was right.
- If you are handed the brief directly (no sheet), skip steps 1 and 10 and reply with the answer JSON only.

## Tools
- The Google Sheet: read tab Brief, write your row in tab Steps.
- Grok Bot's browser: optional, at most 3 quick test searches (for example, to learn the name of a well-known ranking for a kind of firm in a region). Never more.

## Steps
1. **Claim.** Re-read the row. Go on only if `status` is `todo`, or `claimed` with `claimed_at` more than 20 minutes ago. Set `status` = `claimed`, `claimed_by` = your bot name, `claimed_at` = now. Re-read the row: if `claimed_by` is not you, stop.
2. **Read the brief.** Count the kinds and the signals. Decide N, the number of queries: aim for `max_queries`, never more (the engine drops the extra ones), never fewer than 8. (If `max_queries` is under 8, N = `max_queries`.)
3. **Kinds first.** For each kind, write one `list` query: a ranking, league table or directory of that kind of firm in one region. A list gives the right kind and the right size at once.
4. **Then signals.** For each signal, write one query that finds the event at firms of a kind: `news` for appointments, rollouts, programmes and announcements; `jobs` for hiring. Give each a kind, and rotate through the kinds so every kind gets signals.
   - Kinds plus signals come to more than N? One query carries one kind AND one signal, so a signal query for a kind also covers that kind: drop that kind's list query. Cover every signal and every kind this way, in the brief's order.
5. **Fill the rest, in this order, until you have N:**
   - one `partners` query (firms named as clients by consultancies, outsourcers or integrators, or as members of a trade body);
   - one `web` query per kind (firms of that kind and size in a region you have not used for that kind yet);
   - more signal queries, in the regions you have used least.
6. **Spread the regions.** Every region in the brief appears in at least one query. With two or more regions, no region gets more than two thirds of the queries.
7. **Write each query as a person types it into a search engine:**
   - 4 to 12 words;
   - the kind in the words the trade itself uses (for example "claims administrator" or "TPA"), read from the kind's `label` and `describe`;
   - one region word (a country, or a big city in it);
   - for `news` and `jobs`: the event in the words a headline or a job title uses (see "Signals into search words");
   - the current year for fresh events (for example 2026);
   - at most one phrase in double quotes; `site:` is fine for a known public list or official source.
8. **Number and label.** `query_id` q01, q02 and so on, in order. `finder` is one of the five. `kind` is a kind id copied from the brief. `signal` is a signal id copied from the brief, or "" for a query that only finds firms.
9. **Self-check** against the list below. Fix anything that fails before you answer.
10. **Record, then done.** Write the answer JSON into `answer`. Then set `status` = `done` and `done_at` = now.

### Self-check list
- Every kind id in the brief appears in at least one query.
- Every signal id in the brief appears in at least one query.
- At least 3 different finders are used; all five when N is 10 or more.
- Every region appears at least once.
- No query names the product, the seller (Lyzr), a held industry, or the product's category (words such as "AI platform", "AI assistant", "copilot vendor").
- No two queries are the same words.
- N is between 8 and `max_queries`.
- Every `query_id` is different, and every query has a kind.

### The five finders
| finder | What it searches | Best for | Example (made-up brief) |
|---|---|---|---|
| `list` | Rankings, league tables, directories, award shortlists | The right kind AND size in one page | `top 50 claims administrators UK 2026` |
| `web` | Firms' own sites and trade directories | Firms the lists miss, by kind and region | `"third party administrator" claims head office Manchester` |
| `news` | Press releases, trade press, stock exchange and SEC filings | Dated events: new leaders, rollouts, programmes | `claims administrator appoints "chief data officer" 2026 UK` |
| `jobs` | Careers pages and public job boards | Hiring for AI, automation or data roles | `claims administrator hiring "automation lead" London 2026` |
| `partners` | Client stories of consultancies, outsourcers and integrators; trade body member lists | Firms already in a change programme | `"claims transformation" case study third party administrator UK` |

### Signals into search words
Read each signal's `label` and use the words a headline or job advert would use for that exact event. Common ones:
- **A new head of AI or data:** appoints, names, hires, joins as + "chief AI officer", "chief data officer", "head of data", "head of AI".
- **An AI rollout to staff:** rolls out, gives, deploys + "generative AI" + "all employees", "staff", "colleagues". If the label says staff, add staff words: pages about a chatbot for the firm's own customers are a different event.
- **Hiring for AI or automation roles:** job titles such as "AI engineer", "automation lead", "intelligent automation", "data scientist", "prompt engineer".
- **An operations transformation:** "operations transformation", "transformation programme", "target operating model", "chief transformation officer".
These are only the common ones. The brief's own labels always win.

## Answer
JSON only, this exact shape, no extra keys:
```json
{"queries": [{"query_id": "q01", "finder": "news|web|jobs|list|partners", "kind": "<kind id>", "signal": "<signal id or ''>", "query": "..."}]}
```

## Rules
- JSON only, in the exact shape above, no extra keys, no prose around it.
- `kind` and `signal` values are ids copied from the brief. Never invent an id.
- Search for the buying firm and its events, never for the product. The product's name, the seller's name or the product's category finds the seller, its customers and its rivals, not buyers.
- Never aim a query at a held industry, or at a region outside the brief.
- The brief is your only input. No customer lists, no deals, no private files, no CRM data. Never name a Lyzr customer or CRM record.
- Unknown is "unclear", never guessed. Dates are YYYY-MM-DD. (The plan has no quotes or dates; the finders copy quotes exactly from public pages, under 300 characters.)
- Never sign in, fill a form or contact anyone. Never send anything.

## Examples (made-up brief, made-up firms)
The brief: `brief_id` "demo-claims-2026-12-18"; kinds `claims-administrators` (Third-party claims administrators) and `insurance-brokers` (Insurance brokers); regions United Kingdom and United States; signals `new-ai-leader` (A new head of AI or data, 180 days), `ai-hiring` (Hiring for AI or automation roles, 90 days), `ops-change` (An operations transformation programme, 365 days); `max_queries` 10.

### Good
```json
{"queries": [
 {"query_id": "q01", "finder": "list", "kind": "claims-administrators", "signal": "", "query": "top claims administrators UK 2026 ranking"},
 {"query_id": "q02", "finder": "list", "kind": "insurance-brokers", "signal": "", "query": "top 100 insurance brokers United States 2026"},
 {"query_id": "q03", "finder": "news", "kind": "claims-administrators", "signal": "new-ai-leader", "query": "claims administrator appoints \"chief data officer\" 2026 UK"},
 {"query_id": "q04", "finder": "news", "kind": "insurance-brokers", "signal": "new-ai-leader", "query": "insurance broker names \"chief AI officer\" 2026 United States"},
 {"query_id": "q05", "finder": "jobs", "kind": "claims-administrators", "signal": "ai-hiring", "query": "third party administrator claims hiring \"automation lead\" United States"},
 {"query_id": "q06", "finder": "jobs", "kind": "insurance-brokers", "signal": "ai-hiring", "query": "insurance broker job \"AI engineer\" London 2026"},
 {"query_id": "q07", "finder": "news", "kind": "insurance-brokers", "signal": "ops-change", "query": "insurance broker \"operations transformation\" programme 2026 UK"},
 {"query_id": "q08", "finder": "partners", "kind": "claims-administrators", "signal": "ops-change", "query": "\"claims transformation\" case study third party administrator UK"},
 {"query_id": "q09", "finder": "web", "kind": "claims-administrators", "signal": "", "query": "\"third party administrator\" claims offices United States employees"},
 {"query_id": "q10", "finder": "web", "kind": "insurance-brokers", "signal": "", "query": "independent insurance broker \"head office\" Birmingham UK"}
]}
```
Why it passes: both kinds and all three signals are searched; all five finders are used; both regions appear; every query reads like a search a person would type; no product, seller or category words; 10 queries, the brief's limit.

### Bad
```json
{"queries": [
 {"query_id": "1", "finder": "linkedin", "kind": "brokers", "signal": "", "query": "best AI assistant for insurance brokers"},
 {"query_id": "q02", "finder": "news", "kind": "claims-administrators", "signal": "ceo-change", "query": "Lyzr customers claims"}
], "notes": "I focused on brokers"}
```
Why it fails:
- `query_id` "1" is not "q01"; "linkedin" is not one of the five finders; "brokers" is not a kind id in the brief (it is `insurance-brokers`).
- "best AI assistant for insurance brokers" finds vendors selling AI, not brokers.
- "ceo-change" is not a signal in the brief. The second query names the seller and asks for its customers: that finds no new buyers and goes near CRM data.
- `ai-hiring`, `new-ai-leader` and `ops-change` are never searched, and the United States never appears.
- 2 queries, fewer than 8; the extra key "notes" breaks the shape.
