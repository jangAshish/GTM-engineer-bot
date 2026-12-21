# GTM Engineer Bot: the 13-agent Account Engine

A plug-and-play, multi-agent account-based marketing (ABM) engine. A **brief** for any product goes in; checked target companies, their people, draft outreach, account collaterals and a weekly learning summary come out. Bots do the research steps, Python code does every exact check, and one Google Sheet is the record. Built on 18 December 2026.

> Fastest: paste the prompt in [BOOTSTRAP_PROMPT.md](BOOTSTRAP_PROMPT.md) into your Grok Bot. Or clone it, run `bash setup.sh`, create the 13 bots from `agents/`, and start in **demo mode** (made-up sample people only). Full guide: [SETUP.md](SETUP.md).

## Architecture

```mermaid
flowchart LR
  REQ[Campaign request] --> BD[12 Brief desk]
  BD -->|brief JSON| BR[(Brief)]
  BR --> C[01 Conductor]
  C -->|plan / find / resolve / gate / need / redteam| R1[02 Researcher]
  C -->|same research steps, in parallel| R2[03 Researcher 2]
  C -->|people / profile / fact / note| EN[05 Enricher]
  R1 --> ST[(Google Sheet: Steps, Candidates, Companies, People)]
  R2 --> ST
  EN --> ST
  ST --> V[06 Validator]
  C -->|code steps: dedupe, relationship, check, verdict, listcheck, export| PY[engine_checks.py]
  PY --> ST
  ST -->|export| DB[(Database: engine_companies, engine_people, engine_claims, engine_ready, engine_touches)]
  IN[Inbound rows] --> ID[10 Inbound desk]
  ID -->|candidates| C
  SOC[Public posts, news, jobs] --> SOCT[04 Social tracker]
  SOCT -->|new firms| C
  SOCT -->|known-account signals| SR[09 Signals router]
  DB -->|engine_ready| OUT[07 Outreacher]
  OUT -->|drafts for sample people| SP[08 Simulated prospect]
  SP -->|simulated accepts / replies| DB
  DB --> SR
  DB --> CD[11 Collateral desk]
  DB -->|touches by claim type and bet| L[13 Learner]
  L -->|what's working| BD
```

The shared Google Sheet, and optionally the database, carry the state between agents; every agent works from the record, never from memory.

### Pipeline in words
1. **Brief:** Brief desk drafts a brief ([briefs/example-brief.md](briefs/example-brief.md)); the Conductor starts it.
2. **Research:** plan, then finds (in parallel), then dedupe; for each company resolve, relationship, gate, need, check, redteam, verdict.
3. **Enrich:** for each pursued company, people; for each person profile, fact, note; then listcheck.
4. **Validate:** the Validator re-checks every round; nothing gets in without all checks.
5. **Export:** three Export tabs, optionally pushed to the database.
6. **Outreach, collateral, signals:** Outreacher (drafts in demo), Simulated prospect (demo responses), Signals router, Inbound desk, Social tracker, Collateral desk.
7. **Learn:** the Learner writes "what's working" every Friday for the next brief.

## The 13 agents

| # | Agent | Routine | Schedule | Job |
|---|---|---|---|---|
| 01 | [Conductor](agents/01-conductor.md) | Conductor weekday tick | `CRON_TZ=Asia/Calcutta */15 * * * 1-5` | Runs the engine. Starts briefs, ticks the work queue, runs the code steps, and pushes finished exports to the database. |
| 02 | [Researcher](agents/02-researcher.md) | Account engine research poll | `@every 30m` | Does the research steps: plan, find, resolve, gate, need, redteam. Finds firms and checks them against the brief. |
| 03 | [Researcher 2](agents/03-researcher-2.md) | Account Engine research queue | `@every 30m` | A second research worker with the same steps as Researcher (plan, find, resolve, gate, need, redteam), so research runs in parallel. |
| 04 | [Social tracker](agents/04-social-tracker.md) | Social signal scan | `CRON_TZ=Asia/Calcutta 0,30 9-18 * * 1-5` | Watches public social posts, news and hiring signals. Known accounts route to Signals router; new matching firms become fresh candidates. |
| 05 | [Enricher](agents/05-enricher.md) | Enricher account engine queue | `@every 15m` | Does the people steps: people, profile, fact, note. Finds people at pursued firms and drafts their notes. |
| 06 | [Validator](agents/06-validator.md) | Validate research and enrichment rounds | `@every 15m` | Checks every research and enrichment round both ways before anything moves on. No company gets in without all its checks. |
| 07 | [Outreacher](agents/07-outreacher.md) | Process engine_ready sample outreach | `@every 15m` | Reads the approved outreach queue (engine_ready) and does only the named next step. Records each touch and obeys recorded or refused. |
| 08 | [Simulated prospect](agents/08-simulated-prospect.md) | Simulate sample prospect responses | `@every 15m` | Demo only, kept apart from the Outreacher. Plays accepts, replies and meetings for sample people so the whole loop can be shown. |
| 09 | [Signals router](agents/09-signals-router.md) | Route Account Engine signals | `@every 15m` | Routes a reply, accept or visit from a known account to the right person (owner, then partner, then SDR), with context and an opener. |
| 10 | [Inbound desk](agents/10-inbound-desk.md) | Inbound leads check | `@every 15m` | Takes inbound rows (website leads, event lists, webinar sign-ups), checks the firm against the brief and Step Zero, and hands fits to the Conductor as candidates. |
| 11 | [Collateral desk](agents/11-collateral-desk.md) | Account Engine collateral generation | `@every 15m` | One master campaign in, a version for each kind of firm out, plus custom account collaterals and landing-page copy aligned to each firm's sourced claims. Solves "one campaign, 30 industries". |
| 12 | [Brief desk](agents/12-brief-desk.md) | Account Engine brief check | `@every 15m` | Turns a request into a campaign brief, first-draft ad/outreach/calling copy, and a layout spec in the brand rules. Solves "brief to first draft in an hour". |
| 13 | [Learner](agents/13-learner.md) | Weekly Account Engine learning summary | `CRON_TZ=Asia/Calcutta 0 17 * * 5` | Every Friday, reads engine_touches by reason (claim type) and bet, and writes "what's working" for the next brief. |

Machine-readable manifest: [agents/roster.json](agents/roster.json).

## Quickstart

### Option A: One-paste Grok Bot auto-setup (recommended)
Open [BOOTSTRAP_PROMPT.md](BOOTSTRAP_PROMPT.md), copy the prompt block, and paste it into your Grok Bot. It reads this repo, runs `bash setup.sh` (expects `12 of 12 passed`), checks your connectors, creates the Google Sheet "Account Engine (demo)" with every tab, saves the 13 skills, creates the 13 agents with demo guardrails, creates their 13 routines **paused**, and runs a demo smoke test. It finishes by reporting the sheet link and the 13 bots.

### One-paste Supabase backend (optional)
In your Supabase project, open **SQL Editor**, paste [supabase/schema.sql](supabase/schema.sql) and click **Run**. It creates the engine tables and views and is safe to run again. Details: [supabase/README.md](supabase/README.md).

### Option B: Manual setup
```bash
git clone https://github.com/jangAshish/GTM-engineer-bot.git
cd GTM-engineer-bot
bash setup.sh
```

`setup.sh` checks Python 3.9+, creates `.venv`, copies `.env.example` to `.env` if missing, creates working folders, copies the example database map, and runs the engine self-test (`12 of 12 passed`). Then follow [SETUP.md](SETUP.md) to create the sheet, the 13 bots, their skills and routines.

## Folder map

```
.
├── README.md                 this overview
├── BOOTSTRAP_PROMPT.md       one-paste Grok Bot auto-setup prompt
├── SETUP.md                  detailed plug-and-play setup guide
├── setup.sh                  bootstrap + self-test
├── .env.example              environment variables (placeholders only)
├── requirements.txt          no third-party packages needed
├── agents/
│   ├── roster.json           manifest of all 13 agents, routines and schedules
│   └── 01-conductor.md … 13-learner.md
├── engine/
│   ├── engine_checks.py      exact logic: next, check, dedupe, verdict, validate, export, push/pull
│   ├── CONTRACTS.md          brief format, answer shapes, verdict rules, step order
│   ├── conductor-answer-format.md
│   ├── supabase_map.example.json   export column map for the database
│   ├── briefs/               the three briefs used on 18 Dec (two real-product briefs, one made-up control)
│   ├── record/               sheet tab templates (header CSVs) and COLUMNS.md
│   └── skills/               skill sources as plain .md files
├── skills/<skill>/SKILL.md   the 13 Account Engine skills, ready to install
├── briefs/                   example brief (md + json) and brief schema
├── collaterals/TEMPLATE.md   account collateral, landing page, ad and calling brief template
├── supabase/                 schema.sql (one-paste backend) and README.md
└── docs/                     original setup notes, bot instructions and sheet tab layout
```

## Safety guardrails

**Demo mode (default).** Briefs ship with `demo_mode: "yes"`. Every person is made up and named like "Avery (sample)"; the Outreacher makes drafts only; the Simulated prospect plays accepts and replies. No real person is contacted.

**Live mode.** Only with the owner's explicit decision. Real people may be researched from public pages, but nothing is sent to a real buyer without explicit approval, and anything on linkedin.com waits for a person's yes.

**Always:**
- No bot contacts anyone, posts publicly, logs in anywhere or fills a form unless explicitly approved.
- Every quote is copied exactly from the public page it cites; code checks each quote on its page.
- Keys, the salt, passwords and CRM data never go into a chat, skill, file, sheet or log.
- Exclusions are salted domain hashes, never customer names.
