# Setup guide: GTM Engineer Bot (13-agent Account Engine)

## Option A: One-paste Grok Bot auto-setup (recommended)
Open [BOOTSTRAP_PROMPT.md](BOOTSTRAP_PROMPT.md), copy the prompt block and paste it into your Grok Bot. It does steps 2 to 10 below for you, in demo mode, with every routine created **paused**, and reports back the new Google Sheet link and the 13 bots.

## One-paste Supabase backend (optional)
In Supabase, open **SQL Editor**, paste [supabase/schema.sql](supabase/schema.sql) and click **Run**. See [supabase/README.md](supabase/README.md). The engine works without Supabase.

## Option B: Manual setup
The steps below take a fresh clone to a running engine in demo mode, then explain how to move to live mode safely. Allow about 30 to 45 minutes.

## 1. Prerequisites
- **Python 3.9 or newer** (`python3 --version`). The engine uses the standard library only.
- **Git**, to clone this repository.
- An agent platform that can run several bots on one shared computer (the original runs on Grok Bot), with:
  - a **Google Sheets** connector (the record),
  - **web search and web fetch** (research),
  - **scheduled routines**,
  - optionally a **Supabase** database for the export and outreach tables.
- A **private** channel or chat for engine messages (the original used `#engine-sandbox`).

## 2. Clone and bootstrap
```bash
git clone https://github.com/jangAshish/GTM-engineer-bot.git
cd GTM-engineer-bot
bash setup.sh
```
`setup.sh`:
1. checks Python 3.9+,
2. creates `.venv` (falls back to system Python if venv is unavailable),
3. copies `.env.example` to `.env` if `.env` is missing,
4. creates `engine/tmp`, `engine/out` and `tmp`, and copies `engine/supabase_map.example.json` to `engine/supabase_map.json`,
5. runs `python3 engine/engine_checks.py selftest` and prints the next steps.

Expected: `12 of 12 passed`. On the agent computer, put the repo contents so the engine lives at `/workspace/engine` (the bot instructions use that path).

## 3. Environment variables
Edit `.env` locally (it is git-ignored). See [.env.example](.env.example).

| Variable | Needed for | Notes |
|---|---|---|
| `ENGINE_MODE` | Mode switch | `demo` by default. |
| `GOOGLE_SHEET_ID` | Your record sheet | `<YOUR_GOOGLE_SHEET_ID>` placeholder in the template. |
| `SUPABASE_URL` | Optional database | `https://<your-project>.supabase.co`. Leave empty to use only the sheet. |
| `SUPABASE_ANON_KEY` | Optional | Public anon key, if your project needs it. |
| `SUPABASE_ENGINE_KEY` | Optional database writes | Keep it in your platform's secret store. Never print or paste it. |
| `ENGINE_SALT` | Only if a brief lists exclusion hashes | Same salt the brief builder used to hash excluded domains. |
| `SUPABASE_MAP` | Optional | Path to the column map. |

The scripts read keys from the environment only and print counts, never keys. Put secrets in your platform's vault, not in chat or files.

## 4. The Google Sheet (the record)
Create a Google Sheet named "Account engine record" with one tab per CSV in `engine/record/`, header row only:

| File | Tab |
|---|---|
| brief.csv | Brief |
| steps.csv | Steps |
| candidates.csv | Candidates |
| companies.csv | Companies |
| people.csv | People |
| export-companies.csv | Export Companies |
| export-people.csv | Export People |
| export-signals.csv | Export Signals |
| log.csv | Log |
| step-zero.csv | Step Zero |
| lookups.csv | Lookups |

Tab names must match exactly; bots find tabs by name. Freeze row 1 and share the sheet with nobody by default. Column meanings: [engine/record/COLUMNS.md](engine/record/COLUMNS.md). Layout: [docs/sheet-tabs.md](docs/sheet-tabs.md).

## 5. The database (optional)
Fastest: paste [supabase/schema.sql](supabase/schema.sql) into the Supabase SQL Editor and click Run. It creates every table and view below (see [supabase/README.md](supabase/README.md)).

The outreach layer reads and writes these tables (column lists as used on 18 Dec):
- `engine_companies`: exported companies (pursue or watch).
- `engine_people`: exported people, with `sample`, `tz`, `send_window`.
- `engine_claims`: dated signals and facts with `quote` and `quote_hash`.
- `engine_ready`: the approved next-step queue for the Outreacher.
- `engine_touches`: every touch and response, with `status` recorded or refused and `rule_id`.

Fill table names and column renames in `engine/supabase_map.json` (see `_how` inside). The Conductor then pushes with:
```bash
python3 engine_checks.py push-export --run tmp/<brief_id> --map supabase_map.json
```
only when `SUPABASE_URL` is set. The rules that fill `engine_ready` and judge touches (recorded or refused) live in the database side.

## 6. Create the 13 agents
For each agent in [agents/roster.json](agents/roster.json), in order 01 to 13:
1. Create a bot with the agent's name.
2. Paste the **Instructions** block from its spec file (`agents/01-conductor.md` … `agents/13-learner.md`).
3. Replace `<YOUR_GOOGLE_SHEET_LINK>` with your sheet link.

Keep all 13 as personal bots on one account so they share `/workspace/engine`.

## 7. Install the skills
Install each folder in `skills/` as a skill named after the folder (13 skills: checker, conductor, fact, find, gate, need, note, people, plan, profile, redteam, resolve, send-windows). `engine/skills/*.md` holds the same skills as plain files.

| Bot | Skills |
|---|---|
| Conductor | conductor, checker (fallback only) |
| Researcher, Researcher 2 | plan, find, resolve, gate, need, redteam |
| Enricher | people, profile, fact, note, send-windows |

## 8. Create the routines
Create each routine **paused**, with the name and schedule below, and the routine instruction from the agent's spec file.

| Bot | Routine | Schedule |
|---|---|---|
| 01 Conductor | Conductor weekday tick | `CRON_TZ=Asia/Calcutta */15 * * * 1-5` |
| 02 Researcher | Account engine research poll | `@every 30m` |
| 03 Researcher 2 | Account Engine research queue | `@every 30m` |
| 04 Social tracker | Social signal scan | `CRON_TZ=Asia/Calcutta 0,30 9-18 * * 1-5` |
| 05 Enricher | Enricher account engine queue | `@every 15m` |
| 06 Validator | Validate research and enrichment rounds | `@every 15m` |
| 07 Outreacher | Process engine_ready sample outreach | `@every 15m` |
| 08 Simulated prospect | Simulate sample prospect responses | `@every 15m` |
| 09 Signals router | Route Account Engine signals | `@every 15m` |
| 10 Inbound desk | Inbound leads check | `@every 15m` |
| 11 Collateral desk | Account Engine collateral generation | `@every 15m` |
| 12 Brief desk | Account Engine brief check | `@every 15m` |
| 13 Learner | Weekly Account Engine learning summary | `CRON_TZ=Asia/Calcutta 0 17 * * 5` |

## 9. Approvals
Set these actions to **ask first**:
1. Sending any email, message or invitation, to anyone.
2. Posting anywhere other than the private engine channel.
3. Any action on linkedin.com.
4. Any command other than `python3` inside `/workspace/engine`.

## 10. Run the demo
1. Copy `briefs/example-brief.json` into `engine/briefs/` (it has `demo_mode: "yes"`).
2. Tell the Conductor: `new brief example-expenses-demo`.
3. Resume the Conductor, Researcher, Researcher 2, Enricher and Validator routines.
4. Watch tab **Steps**: one plan step, then find steps, then Candidates fills; each company runs resolve, relationship, gate, need, check, redteam, verdict. Pursued companies get made-up people ending "(sample)". At the end the Export tabs fill.
5. Validate a round by hand:
   ```bash
   cd engine && python3 engine_checks.py validate --run tmp/example-expenses-demo
   ```
6. Resume the Outreacher and Simulated prospect to see drafts and simulated accepts/replies for sample people; Collateral desk, Brief desk, Signals router, Inbound desk and Social tracker as needed.

The original briefs are in `engine/briefs/` (`tallyfold-expenses.json` is a made-up control product).

## 11. Switching from demo mode to live mode
1. Keep `demo_mode: "yes"` until the demo runs end to end with the Validator passing.
2. Decide explicitly, as the owner, to research real people; set `demo_mode: "no"` only in the brief you choose.
3. Keep outreach as drafts. Nothing goes to a real buyer without the owner's explicit approval for that send, and nothing happens on linkedin.com without a person's yes.
4. Keep the Simulated prospect off for real people; it is demo only.
5. Fill `ENGINE_SALT` only if the brief lists exclusion hashes.
6. Pause every routine when you stop, so nothing keeps running.

## 12. If something fails
- Self-test fails: read the failing line; re-run `python3 engine/engine_checks.py selftest`.
- A step keeps failing: it is retried once, then that company is held; the reason is in Steps, column `problems`.
- Two bots took one step: claims last 20 minutes and a bot re-reads the row after claiming, so only one goes on.
- Rate limit on a routine: wait; the next run catches up from the Steps tab.
- No Python: use the FALLBACK in [docs/original-setup-v2.md](docs/original-setup-v2.md) with a Checker bot and `skills/checker`.

## Note on agent specs
Specs 01, 02, 03 and 05 use the bots' original instruction text (sheet link replaced by a placeholder). Specs 04 and 06 to 13 were written from each bot's saved description and routine, because those bots stored only a one-line description; review them before relying on them.
