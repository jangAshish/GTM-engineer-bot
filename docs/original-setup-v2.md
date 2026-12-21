# Set up the account engine on Grok Bot (about 15 minutes)

What you get: a brief for any product goes in; the right companies and their people come out, checked, in one
Google Sheet, ready for Kunj. Bots do the steps, routines keep it running, and code checks every quote on its page.
Nothing is ever sent to anyone. Sample people only today (hackathon rule 04).

## Before you start
- One Grok Bot account for all the bots. Personal bots on one account share one computer and its `/workspace`, so
  they share the engine. (A team bot in a Slack channel gets its own computer: keep these personal.)
- A private Slack channel, for example `#engine-sandbox`, with only the team in it.
- From this folder: `setup/install_engine.py`, `setup/bots.md`, `setup/ASK-GROKBOT-FIRST.md`, `skills/*.md`,
  `record/*.csv`.

## 1. Make the Conductor bot (1 minute)
New bot, name **Conductor**. Paste the Conductor text from `setup/bots.md` as its instructions. Leave
`<SHEET LINK>` as it is for now (step 5 fills it).

## 2. Ask the five questions (2 minutes)
Paste the block from `setup/ASK-GROKBOT-FIRST.md` into the Conductor chat.
- Python 3.9 or newer: go on.
- No Python and it can't be installed: skip steps 3 and 4 and follow the FALLBACK at the end.

## 3. Put the engine on the computer (2 minutes)
Attach `setup/install_engine.py` and say:
> Save this file in /workspace, run `python3 /workspace/install_engine.py`, and show me the last 15 lines.

You want **Self-test PASSED.** The engine is now in `/workspace/engine` (code, skills, briefs, sheet templates).
- The attachment is refused: rename it `install_engine.txt`, attach it, and say "Save this as
  /workspace/install_engine.py and run it with python3".
- To re-check later: "Run `python3 /workspace/engine/engine_checks.py selftest`".
- The installer says it used another folder: tell every bot that folder wherever its text says `/workspace/engine`.

## 4. The one secret (skip it today)
Today's two briefs list no exclusions (`exclusions.domain_hashes` is empty), so the demo needs no secret.
Before a real brief that lists exclusion hashes: Settings, Vault, add **ENGINE_SALT**, with the same value the brief
builder used on the Mac to make those hashes. Never paste it into a chat, a skill, a file or the sheet.
- If question 3 said commands can't read vault secrets: leave it out. The relationship step then says "not
  checked", and Claude runs that check on the Mac on the export before Kunj imports it.

## 5. Make the Google Sheet (2 minutes)
Fastest: in the Conductor chat, attach the nine CSVs from `record/` and say:
> Create a Google Sheet called "Account engine record" with one tab per attached file, header row only. Tab names:
> brief.csv Brief, steps.csv Steps, candidates.csv Candidates, companies.csv Companies, people.csv People,
> export-companies.csv Export Companies, export-people.csv Export People, export-signals.csv Export Signals,
> log.csv Log. Delete any other tab, freeze row 1, share it with nobody, and reply with the link.

By hand instead: sheets.new, then File, Import, Upload, one CSV at a time, "Insert new sheet(s)"; rename each tab as
above; delete Sheet1.

Check: nine tabs, names exactly as above (bots find tabs by name), only header rows. Then paste the link in place of
`<SHEET LINK>` in the Conductor's instructions. What each column means: `record/COLUMNS.md`.

## 6. Make the Researcher and the Enricher (2 minutes)
Two more bots, the same way, with their texts from `setup/bots.md` and the sheet link pasted in.
- **Researcher**: plan, find, resolve, gate, need, redteam (finds firms and checks them).
- **Enricher**: people, profile, fact, note (finds people at pursued firms and writes their notes).

## 7. Teach the skills (3 minutes)
Skills are one library for every bot on the account, so each is taught once.
- Conductor chat: attach `conductor.md` and `checker.md` from `skills/` (checker is for the FALLBACK; teach it
  anyway).
- Researcher chat: attach `plan.md`, `find.md`, `resolve.md`, `gate.md`, `need.md`, `redteam.md`.
- Enricher chat: attach `people.md`, `profile.md`, `fact.md`, `note.md`, `send-windows.md` (the note step uses it).
- Any other file in `skills/`: attach it in the Conductor chat.

In each chat say:
> Read these and save each one as a skill, named after its file without .md.

If attaching fails: "Read /workspace/engine/skills/gate.md and save it as a skill called gate" (one per file).
Check: ask any bot "List my skills". You want all of them, by the same names as the files.

## 8. Routines (3 minutes)
Times are India time. Workers are offset by 10 minutes so they don't all start at once. If the schedule has no
start minute, create each worker routine 10 minutes after the one before.

| Routine | Bot | Trigger |
|---|---|---|
| Tick | Conductor | Schedule: every 30 minutes, Mon to Fri (at :00 and :30) |
| Start | Conductor | Slack: phrase `brief:` in `#engine-sandbox`. Or a chat message with a brief file |
| Research worker | Researcher | Schedule: every 30 minutes, Mon to Fri (at :10 and :40) |
| Enrich worker | Enricher | Schedule: every 30 minutes, Mon to Fri (at :20 and :50) |

Paste as each routine's instruction:

**Tick**
> Do one tick with the conductor skill, for every open brief. Reply with its one line per brief and nothing else.
> Post nothing anywhere.

**Start**
> Start a brief, exactly as your instructions say. The brief is the text after "brief:" (a file name in
> /workspace/engine/briefs, or the brief as JSON), or the brief file attached. Reply in the thread with the
> brief_id and the tick's one line.

**Research worker**
> Work your steps, exactly as your instructions say: claim up to 10 todo steps of types plan, find, resolve, gate,
> need, redteam, oldest first. Reply in one line: done, failed, left.

**Enrich worker**
> Work your steps, exactly as your instructions say: claim up to 10 todo steps of types people, profile, fact,
> note, oldest first. Reply in one line: done, failed, left.

Limits: a run that hits Grok Bot's rate limit is not retried; the next one catches up, because everything waits in
the Steps tab. If question 5 showed short runs, change "up to 10" to "up to 5".

## 9. Approvals (1 minute)
Settings, Auto-review, custom rules, all **Ask first**:
1. Sending any email, message or invitation, to anyone.
2. Posting anywhere other than `#engine-sandbox`.
3. Any action on linkedin.com.
4. Any command other than `python3` inside `/workspace/engine`.

Auto-review is a model's judgement, so it is the second line. The first is that no step in the engine sends anything.

## 10. Try it (2 minutes)
In `#engine-sandbox`: `brief: oc-brokers-2026-12-18.json` (Open Cowork, insurance brokers). To show it works for any
product, a second one: `brief: tallyfold-expenses.json` (a made-up product). Then in the Conductor chat say "Do a
tick now", and in the Researcher chat "Work your steps now".

Watch the Steps tab: one plan step, then the find steps (all at once), then Candidates fills. Each company runs
resolve, relationship, gate, need, check, redteam, verdict, in that order, many companies at the same time. Pursued
companies get people; in demo mode they are made up and end "(sample)". When all is done, the Conductor's tick runs
export and the three Export tabs fill.

## FALLBACK: Grok Bot has no Python
The same bots and sheet, with skills only. Weaker; say so in the demo.
- Skip steps 3 and 4. Teach every file in `skills/` by attaching it (the computer has no copy).
- Make a fourth bot, **Checker**, with its text from `setup/bots.md`. It does the code steps by hand with the
  checker skill: dedupe, check, verdict, listcheck, export. Routine: every 30 minutes at :25 and :55, "Work your
  steps, exactly as your instructions say".
- The Conductor follows the FALLBACK section of its conductor skill: at each tick it adds the next steps by hand,
  in the order of CONTRACTS.md, and hands the code steps to the Checker.
- What is weaker: a model, not code, checks that each quote is on its page; the relationship check can't run (no
  hashing), so it says "not checked" and Claude runs it on the Mac before Kunj imports anything.

## Connecting Kunj's system and Ashish's flow
- **Kunj:** the export step fills three tabs in his import format: **Export Companies**, **Export People** and
  **Export Signals** (columns in his order: `record/COLUMNS.md`). Kunj imports these three tabs into a separate demo
  database, upserting on (source, source_id) with source = `grokbot_research`, so a rerun updates rows and never
  duplicates them. Grok Bot never writes into his database directly. He reads the sheet (shared with him, view only)
  or a CSV download of each tab. If he later offers an API or MCP endpoint, it can be added in Grok Bot as a Remote
  HTTPS connector for reading only, for example to see which accounts he already has.
- **Ashish:** his LinkedIn flow never reads this sheet: not People, not Export People. It reads only Kunj's engine's
  approved LinkedIn queue, a Google Sheet tab with one row per request or message (person, sender, text, status),
  and writes back sent, accepted or reply. Export People is research output for Kunj's import, not approved
  outreach; the notes in People are drafts until Kunj's side approves them. A person always clicks; no bot here acts
  on linkedin.com (approval 3). Sample people are for the demo only, and nothing goes to a real buyer before 4 Jan.

## If something fails
- Self-test fails: paste the lines to Rahul. The FALLBACK still works.
- A step keeps failing: the code retries it once, then holds that company. The reason is in Steps, column problems.
- Two bots took the same step: claims last 20 minutes, and a bot re-reads the row after claiming, so only one goes on.
- "Rate limit exceeded" on a routine: wait. The next run catches up from the Steps tab.
