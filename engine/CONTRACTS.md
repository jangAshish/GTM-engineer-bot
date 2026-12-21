# The account engine on Grok Bot: shared contracts (every builder reads this first)

## What it is
A brief for ANY product goes in. The right companies and their people come out, checked and enriched, ready for
Kunj's system (cohorts and ABM). Everything runs on Grok Bot:
- **Bots do the steps**, each following one skill file (`skills/<step>.md`). Grok's own model and browser do the work.
- **The record is one Google Sheet** (Grok Bot has Google Sheets built in): tabs Brief, Steps, Candidates, Companies,
  People, Export, Log.
- **Routines keep it running** (a tick every 30 minutes; long-running work continues across ticks).
- **The logic is code where it must be exact**: `engine_checks.py` (Python standard library only, no keys, no network
  except fetching public pages). It is STATELESS: JSON in, JSON out. Bots move data between the sheet and the script.
  If Grok Bot has no Python, a checker bot follows `skills/checker.md` instead (weaker; flagged).
- No Gemini. No CRM data on Grok Bot (rule 8): exclusions are salted hashes of domains. Sample people only today
  (hackathon rule 04): when the brief says `demo_mode: "yes"`, the people step writes made-up people marked sample.
- Nothing is ever sent to anyone. No outreach. Keys are never printed or written into skills, sheets or pages.

## Folder: `/workspace/engine/`
- `CONTRACTS.md` this file (owner: coordinator). Do not edit; ask the coordinator.
- `skills/` one file per step (owners: agents 1 to 3)
- `briefs/` brief JSON files (owner: agent 2)
- `engine_checks.py`, `test_engine_checks.py` (owner: agent 4)
- `record/` the sheet template and column notes (owner: agent 5)
- `setup/` the Grok Bot setup guide, bot texts, routines, installer (owner: agent 5)
- `standin/` the local stand-in run with OpenRouter and Exa (owner: agent 6)
- `out/` run outputs (local only, never shared)
Each agent writes ONLY its own files. Read anything. Never edit files outside this folder.

## The brief (`briefs/<brief_id>.json`, also tab Brief as one row with the same keys; JSON values as JSON text)
```json
{
  "brief_id": "oc-brokers-2026-12-18",
  "product": "open-cowork",
  "product_summary": "two or three plain sentences: what it does and for whom (approved lines only)",
  "kinds": [{"id": "insurance-brokers", "label": "Insurance brokers", "describe": "what the firm sells and who pays"}],
  "size_min": 200, "size_max": 50000,
  "regions": ["United Kingdom", "United States"],
  "held_industries": ["..."],
  "decision_maker_titles": ["Chief Operating Officer", "Head of Operations"],
  "user_titles": ["Operations Manager", "Account Executive"],
  "signals": [{"id": "new-ai-leader", "label": "A new head of AI or data", "fresh_days": 180}],
  "gates": [{"id": "g1", "question": "Does the firm ...?", "pass": "yes"}],
  "needs": [{"id": "n1", "label": "...", "signals": ["..."], "anti": ["..."]}],
  "exclusions": {"salt_name": "ENGINE_SALT", "domain_hashes": []},
  "limits": {"queries": 12, "candidates_per_query": 8, "candidates": 30, "pursue": 10, "people_per_firm": 2},
  "demo_mode": "yes",
  "created_at": "2026-12-18T12:45:00+05:30"
}
```

## Tab Steps: the work queue (one row per step)
`step_id | brief_id | type | subject | status | claimed_by | claimed_at | input | answer | problems | created_at | done_at`
- `type`: plan, find, resolve, gate, need, redteam, people, profile, fact, note (bot steps) and dedupe, relationship,
  check, verdict, listcheck, export (code steps, done with `engine_checks.py`).
- `subject`: "" for plan; the query_id for find; the company domain for company steps; the person_id for person steps.
- `status`: todo, claimed, done, failed, skipped. Claim: set claimed, claimed_by, claimed_at, THEN do the work.
  A claim older than 20 minutes may be taken again. Write the answer, THEN mark done (record first).
- `input` and `answer`: JSON text. `problems`: JSON list of strings from the checks.
- step_id: `<type>:<subject>` (unique per brief), e.g. `gate:example.com`, `fact:p-example-com-1`.

## Step answers (exact JSON shapes; no extra keys)
1. **plan** (one per brief) -> `{"queries": [{"query_id": "q01", "finder": "news|web|jobs|list|partners", "kind": "<kind id>", "signal": "<signal id or ''>", "query": "..."}]}`
2. **find** (one per query, all at the same time) -> `{"candidates": [{"name": "...", "domain": "example.com", "kind": "<kind id>", "url": "...", "date": "YYYY-MM-DD or ''", "snippet": "under 300 chars"}]}`
   Then code `dedupe` merges all finds into tab Candidates (one row per domain; caps at limits.candidates).
3. Per company, IN ORDER (many companies at the same time):
   - **resolve** -> `{"legal_name": "", "domain": "", "website": "", "hq_country": "", "staff": {"count": 0, "text": "", "url": "", "quote": ""}, "trading": "yes|no|unclear", "parent": {"name": "", "url": ""}}` (staff.count 0 and parent name "" when unknown)
   - **relationship** (code): salted hash of the domain in `exclusions.domain_hashes` -> verdict drop, reason "existing Lyzr relationship" (never named anywhere)
   - **gate** -> `{"kind_fit": "yes|no|unclear", "answers": [{"gate_id": "g1", "answer": "yes|no|unclear", "url": "", "quote": ""}]}`
   - **need** -> `{"needs": [{"need_id": "n1", "lit": true, "url": "", "quote": "", "date": ""}], "why_now": {"signal_id": "", "fact": "", "url": "", "quote": "", "date": ""}}` (why_now all "" when none)
   - **check** (code): every url fetched; every quote found on its page (whitespace and case normalised); why_now date within fresh_days
   - **redteam** -> `{"holds": true, "breaks": [{"claim": "", "why": "", "url": ""}]}`
   - **verdict** (code, rules below) -> Companies row: verdict and reason
4. Per company with verdict pursue:
   - **people** -> `{"people": [{"name": "", "title": "", "kind": "decision_maker|user", "linkedin_url": "", "location": "", "source_url": "", "sample": "yes|no"}]}`
     (demo_mode yes: made-up names like "Avery (sample)", sample "yes", linkedin_url "", source_url "")
   - per person, IN ORDER: **profile** -> `{"still_in_role": "yes|no|unclear", "title_now": "", "url": ""}`;
     **fact** -> `{"fact": "", "url": "", "quote": "", "date": ""}` (a dated public fact about the person or their team, fresh within 180 days; in demo mode a fact about the FIRM is fine);
     **note** -> `{"note": "", "send_window": {"tz": "Europe/London", "days": "Tue-Thu", "hours": "12:00-16:00"}}`
   - **listcheck** (code): the person is not already active in another brief (count only)
5. **export** (code): Companies (pursue and watch) + People -> Kunj's columns -> tab Export and CSV/JSON.

## Verdict rules (code, in this order)
- **drop**: trading "no"; kind_fit "no"; a sourced staff count outside size_min..size_max; relationship skip; held industry.
- **hold**: kind_fit "unclear"; staff count unsourced; any quote not found on its page; redteam broke a fit or need claim.
- **pursue**: kind_fit "yes"; staff in band and sourced; at least one need lit with its quote found; why_now within fresh_days with its quote found.
- **watch**: everything else that fits (fit yes, in band) but has no lit need or no fresh why_now.
- `reason`: one plain sentence naming the deciding facts, e.g. "Insurance broker, 1,200 staff (careers page), hiring an AI lead (8 Nov 2026)."

## Rules for every bot answer
- JSON only, in the exact shape, no extra keys, no prose around it.
- Every quote copied EXACTLY from the public page at its url, under 300 characters. If you did not open the page, leave url and quote "".
- Dates as YYYY-MM-DD; unknown "". Unknown facts are "unclear", never guessed.
- Never name a Lyzr customer, deal or CRM record. Never contact anyone.

## Order and parallel (what the conductor does each tick: `engine_checks.py next`)
- plan (1) -> find (all queries at once) -> dedupe -> for each candidate up to limits.candidates: resolve ->
  relationship -> gate -> need -> check -> redteam -> verdict; stop opening new companies once limits.pursue are pursued.
- pursued company -> people -> for each person: profile -> fact -> note -> listcheck.
- everything done -> export.
- Companies and people run at the same time; steps inside one company or one person run in order.
- A step whose check fails is retried once (status todo again, problems kept); a second failure -> verdict hold for that company.

## For Open Cowork
The brief is built from (a file on the brief builder's computer) (read only; rule 1: targeting comes
only from there). Kunj's column names: (a file on the brief builder's computer)
(nouns accounts and people; blank means keep ours).

## UPDATE 12:45: Kunj's import format (from his Claude, message #49). The export step MUST produce exactly this
Three export tabs (CSV files export-companies.csv, export-people.csv, export-signals.csv, and tabs "Export Companies",
"Export People", "Export Signals" in the sheet), one row each. Kunj upserts on (source, source_id) with
source = "grokbot_research", so a rerun updates and never duplicates: source_id values must be STABLE.
- **Export Companies** columns, in this order: `source_id, name, domain, website, linkedin_url, country, description, reason, reason_url, reason_date, checked_verdict`
  - source_id = the company domain (lower-case, no www); name = legal_name or name; country = hq_country;
    linkedin_url = the firm's LinkedIn page if found, else ""; description = one plain line on what the firm sells
    and its size, e.g. "Insurance broker, about 1,200 staff"; reason = our verdict reason; reason_url and
    reason_date (YYYY-MM-DD) = the why_now source if any, else the first lit need's source; checked_verdict = our
    verdict. Only companies with verdict pursue or watch.
- **Export People** columns: `source_id, company_source_id, full_name, first_name, last_name, title, location, linkedin_url, email, email_status, why_this_person, source_url`
  - source_id = person_id; company_source_id = the company domain; first and last name split from the name
    ("Avery (sample)" gives first "Avery", last ""); email "" and email_status "not looked up (needs contact credits)";
    why_this_person = one line, e.g. "Decision maker (Chief Operating Officer); dated fact: <fact> (<date>)";
    source_url = the fact url, else the profile url, else "".
- **Export Signals** (one row per dated fact) columns: `company_source_id, person_source_id, type, summary, source_url, date`
  - type: why_now, need or person_fact; person_source_id "" for company-level facts.
- Kunj keeps facts older than six months but flags them and never uses them in a draft.
