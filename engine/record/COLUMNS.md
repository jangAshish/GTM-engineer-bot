# The record: one Google Sheet, nine tabs

The sheet is the engine's whole memory. Bots read and write it; `engine_checks.py` never keeps anything itself.
Each CSV in this folder is the header row for one tab. Tab names must be exactly as below: bots find tabs by name.

| File | Tab | One row per |
|---|---|---|
| brief.csv | Brief | brief |
| steps.csv | Steps | step of work |
| candidates.csv | Candidates | company found (after merging repeats) |
| companies.csv | Companies | company checked |
| people.csv | People | person |
| export-companies.csv | Export Companies | company for Kunj (pursue or watch only) |
| export-people.csv | Export People | person for Kunj |
| export-signals.csv | Export Signals | dated fact for Kunj |
| log.csv | Log | thing that happened |

General rules: dates are YYYY-MM-DD, times are ISO (2026-12-18T13:05:00+05:30). JSON columns hold JSON text.
Unknown is "unclear" or "", never a guess. No customer, deal or CRM names anywhere in the sheet.

## Brief
The brief's keys, one per column, the same as `briefs/<brief_id>.json` (CONTRACTS.md). Lists and objects are JSON.
- **brief_id**: the brief's name, e.g. oc-brokers-2026-12-18. Every other tab points back to it.
- **product**, **product_summary**: what we sell, in two or three approved lines.
- **kinds**: the kinds of firm we want (JSON). **size_min**, **size_max**: the staff band.
- **regions**, **held_industries**: where to look; industries we never take.
- **decision_maker_titles**, **user_titles**: who to find at each firm.
- **signals**: the dated events that make "why now" (JSON, each with fresh_days).
- **gates**: yes or no questions a firm must pass (JSON). **needs**: the problems we solve, with signs (JSON).
- **exclusions**: salted hashes of domains we must skip (existing Lyzr relationships). Never names.
- **limits**: how many queries, candidates, pursued firms and people per firm.
- **demo_mode**: "yes" means made-up people only. **created_at**: when the brief started.

## Steps (the work queue)
- **step_id**: `<type>:<subject>`, e.g. `gate:example.com`. Unique within a brief.
- **brief_id**: which brief.
- **type**: the step. Bot steps: plan, find, resolve, gate, need, redteam, people, profile, fact, note. Code steps:
  dedupe, relationship, check, verdict, listcheck, export.
- **subject**: "" for plan; the query id for find; the domain for company steps; the person id for person steps.
- **status**: todo, claimed, done, failed or skipped.
- **claimed_by**, **claimed_at**: which bot took it, and when. A claim older than 20 minutes can be taken again.
- **input**: what the step needs (JSON). **answer**: what the step produced (JSON, exact shape in CONTRACTS.md).
- **problems**: what the code checks found wrong (JSON list). A step that fails its check runs once more.
- **created_at**, **done_at**: when it was queued and finished.

## Candidates
- **brief_id**, **domain** (lower case, no www; one row per domain), **name**, **kind** (a kind id from the brief).
- **url**, **date**, **snippet**: where we first saw the firm, the page's date, and a short extract.
- **query_ids**: which searches found it (JSON list). **hits**: how many times it was found.
- **rank**: its place in the queue (more hits first). **status**: open, queued or capped (past limits.candidates).
- **created_at**: when it was added.

## Companies
- **domain**: the key, lower case, no www. **name**: as found. **kind**: the kind id.
- **legal_name**, **website**, **hq_country**: from the resolve step.
- **staff_count**: a number, 0 when unknown. **staff_text**: the page's own words, e.g. "about 1,200 employees".
  **staff_url**: the page that says it.
- **trading**: yes, no or unclear. **parent**: the owner or parent firm as JSON {name, url}, both "" if none found.
- **kind_fit**: yes, no or unclear. Is it the kind of firm the brief wants?
- **gates**: each gate's answer with its link and exact quote (JSON list).
- **needs**: each need, lit or not, with link, quote and date (JSON list).
- **why_now**, **why_now_url**, **why_now_date**: the freshest dated reason to talk now, and its source.
- **relationship**: the code's check against the salted list: clear, skip (an existing Lyzr relationship; never
  named) or "not checked" (fallback only).
- **quotes_found**, **quotes_total**: how many quotes the code found on their pages, out of how many.
- **redteam**: the red team's answer as JSON {holds, breaks}.
- **verdict**: pursue, watch, hold or drop (the code's rules, CONTRACTS.md). **reason**: one plain sentence naming
  the deciding facts.
- **updated_at**: last change.

## People
- **person_id**: p-<domain with dashes>-<n>, e.g. p-example-com-1. **brief_id**, **domain** (their firm).
- **name**: full name. Made-up people end "(sample)". **title**: job title.
- **kind**: decision_maker or user. **linkedin_url**: their profile ("" in demo mode).
- **location**, **tz**: where they work and their time zone, e.g. Europe/London.
- **still_in_role**: yes, no or unclear (profile step).
- **fact**, **fact_url**, **fact_date**: a dated public fact about them or their team, under 180 days old.
- **note**: a draft note. A bot never sends it, and nothing reads it to send: outreach goes only through Kunj's
  engine's approved LinkedIn queue.
- **send_window**: the best time to reach them, as JSON {tz, days, hours}.
- **email**: "" today. **email_status**: "not looked up (needs contact credits)".
- **sample**: yes for made-up people, no for real ones.
- **status**: in progress, ready (every step done and checked), held (a check failed twice, or no longer in the
  role) or active elsewhere (already in another brief).
- **updated_at**: last change.

## Export Companies (Kunj imports this; columns and order are his)
Only companies with verdict pursue or watch. Kunj upserts on (source, source_id) with source "grokbot_research",
so source_id must never change between runs.
- **source_id**: the domain, lower case, no www. **name**: legal_name, else name. **domain**, **website**.
- **linkedin_url**: the firm's LinkedIn page if found, else "". **country**: hq_country.
- **description**: one plain line, e.g. "Insurance broker, about 1,200 staff".
- **reason**: our verdict reason. **reason_url**, **reason_date**: the why-now source, else the first lit need's.
- **checked_verdict**: pursue or watch.

## Export People
Research output for Kunj's import, not approved outreach. Ashish's LinkedIn flow never reads it.
- **source_id**: person_id. **company_source_id**: the firm's domain.
- **full_name**, **first_name**, **last_name**: "Avery (sample)" gives first "Avery", last "".
- **title**, **location**, **linkedin_url**.
- **email**: "". **email_status**: "not looked up (needs contact credits)".
- **why_this_person**: one line, e.g. "Decision maker (Chief Operating Officer); dated fact: ... (2026-11-08)".
- **source_url**: the fact's link, else the profile link, else "".

## Export Signals (one row per dated fact)
- **company_source_id**: the firm's domain. **person_source_id**: the person_id, or "" for a fact about the firm.
- **type**: why_now, need or person_fact. **summary**: the fact in one line.
- **source_url**, **date**: where it is and when. Kunj keeps facts older than six months but flags them and never
  uses them in a draft.

## Log
- **at**: when. **brief_id**, **step_id**: what it was about ("" if general).
- **who**: the bot or routine (Conductor, Researcher, Enricher, Checker). **what**: a short label, e.g. claimed,
  done, retried, held, exported. **detail**: one plain line. Never a key, a password or CRM data.

## Step Zero (written by Kunj's sync and by the Mac through the chat; read by the conductor only when the brief has "step_zero": "sheet")
brief_id, domain, answer ("skip" or "clear" only, never a reason), checked_at. Any row that says skip wins, whatever its checked_at; otherwise clear.

## Lookups (designed, unused today)
lookup_id, brief_id, domain, kind (company or people), status (asked, done or refused), result (JSON text), credits, asked_at, done_at.
