---
name: conductor
description: >-
  The Conductor bot's skill. Keeps the whole engine moving on Grok Bot. Each
  tick it reads the sheet, asks engine_checks.py what comes next, adds the new
  steps, runs the code steps and writes their results into the right tabs, and
  leaves the bot steps to the worker bots (it works one itself only when a
  person says so). It never contacts anyone and never sends anything.
---
# conductor: keep the engine moving, one tick at a time

## When to use
- Every tick: the Tick routine, every 30 minutes.
- Right after a new brief: the Start routine (your bot text says how to add the brief and its `plan:` row). Then run a tick at once.
- When a person says "do a tick now".
- First, every time: run `python3 --version`. If it fails, use the FALLBACK section at the end instead of Steps.

## What you get
- The Google Sheet. Read: tabs Brief, Steps, Candidates, Companies, People. Write: Steps, Candidates, Companies, People, Export Companies, Export People, Export Signals, Log. Each tab's first row holds its column names (record/COLUMNS.md).
- The Steps columns: `step_id | brief_id | type | subject | status | claimed_by | claimed_at | input | answer | problems | created_at | done_at`
- The engine folder `/workspace/engine/` with `engine_checks.py`. If the installer said another folder, use that one wherever this skill says `/workspace/engine`.
- The answer of `next`: `{"create": [step rows to add], "run": [code steps to run now with their command]}`, plus `"done"`, `"counts"` and sometimes `"People"` (see Answer).

## Tools
- The Google Sheet (Grok Bot's built-in Google Sheets).
- The command line on Grok Bot's computer: `python3` only, always from the folder `/workspace/engine` (`cd /workspace/engine` first). Write files with your file tool, never with `echo` (echo breaks quotes).
- Grok Bot's browser: only if a person asks you to work a bot step, and then only as that step's skill says.

## Steps (one tick)
Do steps 1 to 6 for each open brief, oldest `created_at` first. A brief is open until `next` says `"done": true` for it.

1. **Read the sheet.**
   - Brief: this brief's row, as ONE JSON object keyed by the header row. Cells may stay as text: the script reads the JSON text in them itself.
   - Steps, Candidates, Companies, People: each whole tab, as a list of row objects keyed by the header row (the tab's raw values with the header row first also work). The script picks this brief's rows itself. Skip empty rows.
2. **Save the files** with your file tool in `/workspace/engine/tmp/<brief_id>/`: `brief.json`, `steps.json`, `candidates.json`, `companies.json`, `people.json`, and `step_zero.json` from tab Step Zero (`[]` if the tab is empty or missing). Never put a key or a secret in them.
3. **Ask what comes next.** From `/workspace/engine`, run:
   `python3 engine_checks.py next --brief tmp/<brief_id>/brief.json --steps tmp/<brief_id>/steps.json --candidates tmp/<brief_id>/candidates.json --companies tmp/<brief_id>/companies.json --people tmp/<brief_id>/people.json --step-zero tmp/<brief_id>/step_zero.json`
   - Always from `/workspace/engine`: the commands in `run` start `python3 engine_checks.py` and name these same files, so they work as they are only from there.
   - It prints one JSON object. If it prints `{"error": ...}`, nothing, or text that is not JSON: one Log row (what "error", detail = its last line), and skip this brief until the next tick. Never work out the order yourself while Python works.
4. **Do exactly what the answer says, in this order:**
   1. `create`: append each row to tab Steps exactly as given. Skip a row whose step_id already exists for the same brief_id (another run may have added it).
   2. `People` and `Log` (if present): write those rows to tab People (key `person_id`) and tab Log (always added).
   - `step_zero_wanted` (if present) is the Step Zero list still unanswered. Post it to Rahul's Claude exactly as given, one per line: a domain as it is, and an owner key (a company's parent) as `owner:<normalised name>|<parent name as written>`. Its answer comes back as Step Zero rows; the company waits until then.
   3. `run`: each item is `{"step_id", "type", "subject", "command"}`. Run each code step at most once per tick. For each item, in the order given:
      - claim its Steps row: `status` claimed, `claimed_by` "Conductor", `claimed_at` now;
      - run its `command` exactly as given (it carries `--step`), from `/workspace/engine`;
      - it prints one JSON object: `{"answer": ..., "problems": [...]}` plus rows under tab names (`Candidates`, `Companies`, `People`, `Export Companies`, `Export People`, `Export Signals`);
      - write it (see "Writing results"): first the rows under tab names, then `answer` and `problems` into the step's row, THEN `status` done and `done_at`;
      - if it fails (`{"error": ...}`, no JSON, or an exit code that is not 0): set the row back to `todo`, clear `claimed_by`, and write a Log row with the last line. If the same step also failed on the last tick, set `status` failed and write a Log row "needs a person" (the script then treats that company as stuck).
   4. **Validator agent, before every push** (update 8). From `/workspace/engine` run:
   `python3 engine_checks.py validate --run tmp/<brief_id>`
   - It checks every company both ways. A pursue must pass every gate (fit, trading, sourced staff count, Step Zero clear, red team holds, a why-now or need of 183 days or less, re-read by code, so a person's fact alone doesn't count; a ready person with a dated fact). If it doesn't, it's demoted, and the push sends it as watch with the failed checks.
   - A hold, watch or drop with a fixable reason (a page failed, a quote not found, a count not sourced) is listed under retry. Plan one retry step for each, through the normal retry rule.
   - Any candidate with no verdict is listed under stuck. Put it back in the queue.
   - Write one Log row: what "validator", detail = its counts line. Nothing slips out silently.
4. **Push to Kunj's DEMO database**, only if `SUPABASE_URL` is set (if it is not, skip this: nothing changes). When this pass recorded a `verdict`, `people`, `listcheck` or `export` step: save the files again (step 2), then run, from `/workspace/engine`:
      `python3 engine_checks.py push-export --run tmp/<brief_id> --map supabase_map.json`
      - It prints counts only, never the key. Never type, paste or print SUPABASE_ENGINE_KEY.
      - If it fails (exit code not 0, or `"error"` or `"failed"` above 0): write one Log row (what "push failed", detail = its printed line) and keep going. The Sheet stays the record; the next tick pushes again.
5. **Loop.** Go back to step 1 while the last pass created rows or ran a code step for the first time this tick. Stop after 20 minutes (or the run's time cap, if smaller): the next tick carries on.
6. **Finished or stopped.**
   - `"done": true`: the brief is finished and exported. Write a Log row (what "brief done", detail from `counts`) and skip this brief on later ticks.
   - `counts.stopped` is not empty (for example "the plan step failed twice"): write it in the Log, word for word. A person must look.
7. **Bot steps are the workers' job.** The Researcher takes plan, find, resolve, gate, need and redteam; the Enricher takes people, profile, fact and note. Leave those rows `todo` for them, and leave all the find rows `todo` together so they can run at the same time.
   - If a `todo` bot step has waited more than 60 minutes with nobody claiming it, write a Log row (what "worker idle", detail "<type> steps waiting") so a person can nudge that worker.
   - Work a bot step yourself only when a person tells you to (for example, when the plan allows too few routines for worker bots). Then follow that step's own skill (`skills/<type>.md`), one step at a time: claim, work, record the answer, then mark done.
8. **Report.** One Log row per brief (who "Conductor", what "tick"), its detail from the last `counts`: new, run, waiting_for_workers, retries, pursued of pursue_limit, stuck. Reply with the same line, one line per brief, nothing else.

### The salt check (once a tick, before the first relationship step)
- Run `python3 engine_checks.py hash --domain example.com`. It prints `"salted": true` when ENGINE_SALT is set. It never shows the salt.
- `"salted": false`: write a Log row "relationship not checked: ENGINE_SALT is not set" and carry on. Every relationship result is then "clear" without a real check, so the Mac runs this check on the Export file before anything reaches Kunj. Never type, ask for or paste the salt yourself.

### Writing results
- Write exactly what the script prints. Never change a value, never round a number, never fix a quote.
- `answer` and `problems` cells get the JSON text of those two values. A code step's answer is never empty when it is done.
- Rows under a tab name: update the row with the same key, or add a row if there is none. Keys: Steps `brief_id` + `step_id`; Candidates `brief_id` + `domain`; Companies `domain`; People `person_id`; Export Companies and Export People `source_id`. Log rows are always added, never changed.
- The `export` step: replace all rows of tabs Export Companies, Export People and Export Signals with the rows it gives. Kunj imports these, and their columns and order are his, so never reorder them. Never edit the Export tabs by hand.
- JSON cells (`input`, `answer`, `problems`, and the JSON columns of Companies and People) hold JSON text only.
- Times are ISO with the offset, for example 2026-12-18T13:05:00+05:30. Dates are YYYY-MM-DD.

## Claim and retry rules
- **Claim first.** Set `status` claimed, `claimed_by`, `claimed_at`, THEN do the work. Re-read the row after claiming: if `claimed_by` is not you, leave it.
- **A claim older than 20 minutes may be taken again.** The bot that held it has stopped.
- **Record first.** Write the answer (and any rows for other tabs), THEN set `status` done and `done_at`. A step marked done always has its answer.
- **One step at a time.** Claim only the step you are about to do.
- **Retry once, as a new row.** When a bot step's answer fails its checks, `next` adds a new row `<type>:<subject>:retry` (its input has `attempt` 2, the `problems` and the `previous_answer`). The first row stays as it is. If the retry fails too, that company ends at hold; if it was the plan, the brief stops (`counts.stopped`). The script decides all of this; you only write what it prints.
- **Statuses** are only todo, claimed, done, failed and skipped.

## Stop rule
- The script opens no new companies once `limits.pursue` companies are pursued: `next` simply creates no more `resolve` rows. Companies already started finish their steps, and pursued companies go on to people.
- While Python works, never create a step yourself and never restart a company the script has left alone.

## Answer
You give no step answer of your own. The shapes you handle:
- `next` prints: `{"create": [step rows to add], "run": [code steps to run now with their command]}`, where each run item is `{"step_id": "...", "type": "...", "subject": "...", "command": "..."}`, plus `"done": true|false`, `"counts": {...}` and, when people are ready to record, `"People": [rows]`.
- a code step run with `--step` prints: `{"answer": {...}, "problems": [...]}` plus rows under tab names, for example `"Candidates": [rows]` or `"Export Companies": [rows]`.
- a Steps row: `step_id | brief_id | type | subject | status | claimed_by | claimed_at | input | answer | problems | created_at | done_at`
- each bot step's answer: the exact shape in its own skill (CONTRACTS.md, "Step answers").
- your reply after a tick: one line per brief, for example
  `demo-claims-2026-12-18: new 3, ran 1, waiting for workers 2, retries 1, pursued 2 of 10, stuck 0`

## Rules
- **Never contact anyone and never send anything.** No email, message, connection request, form or call. The engine only finds and checks; people decide later.
- Post only in #engine-sandbox. Never open linkedin.com. Run no command other than `python3` inside `/workspace/engine`.
- Verdicts come from the script while Python works. Never write or change a verdict, a check result or a bot's answer yourself.
- If a person has you do a bot step: quotes copied EXACTLY from the public page at its url, under 300 characters; dates YYYY-MM-DD; unknown is "unclear", never guessed; JSON only.
- Never name a Lyzr customer, deal or CRM record. Never put CRM data in the sheet, a file, a prompt or the Log. Exclusions are salted hashes only, and the relationship check never names anyone.
- Never print, log or write the value of ENGINE_SALT or any key. The script reads the salt from the environment by itself.
- Never sign in to a website and never fill a form.
- Keep the Log plain: one line per event, no secrets, no personal data beyond what the People tab already holds.

## FALLBACK: no Python on Grok Bot
Use this only when `python3 --version` fails and Python cannot be installed (setup/ASK-GROKBOT-FIRST.md, question 1). It is weaker: say so in the demo.
1. Every tick, first write a Log row: what "fallback", detail "steps by hand, checks by the Checker bot, not code".
2. **You create the steps by hand**, in the order in CONTRACTS.md ("Order and parallel"). Add a step only when the one before it is done:
   - a new brief: `plan:` (the Start routine adds it).
   - plan done: one `find:<query_id>` per query in its answer, all at once.
   - every find done (or failed): `dedupe:`.
   - per company, in the Candidates `rank` order, up to `limits.candidates`, all at the same time (or `limits.parallel` at a time, if the brief sets it), and none new once `limits.pursue` are pursued: `resolve:<domain>`, then `relationship:<domain>`, `gate:<domain>`, `need:<domain>`, `check:<domain>`, `redteam:<domain>`, `verdict:<domain>`.
   - per pursued company: `people:<domain>`. When it is done, add one People row per person in its answer (`person_id` p-<domain with dashes>-<n>, for example p-northgate-example-com-1; `status` "in progress"), then per person: `profile:<person_id>`, `fact:<person_id>`, `note:<person_id>`, `listcheck:<person_id>`.
   - everything done: `export:`.
   New rows: `status` todo, `created_at` now, `input` the JSON the step needs (for find, the query object from the plan's answer plus the brief's regions, size_min, size_max, held_industries and max_candidates; for a company step, `{"domain": "...", "name": "...", "kind": "..."}`; for a person step, the person's object from the people step's answer plus `person_id`).
3. **The code steps go to the Checker bot** (`skills/checker.md`): dedupe, relationship, check, verdict, listcheck and export. If there is no Checker bot, do them yourself by following `skills/checker.md`. Never skip one.
4. **Retries by hand:** when a check finds problems in a bot step's answer, add `<type>:<subject>:retry` with `input` = the first input plus `"attempt": 2`, the `problems` and the `previous_answer`, and the same problems in its `problems` cell. A second failure: that company's verdict is hold.
5. **The relationship check** cannot be worked out without code, so the Checker writes "not checked" in the company's `relationship` column. The Mac runs this check on the Export file before anything reaches Kunj.
6. The claim rules, "Writing results" and every Rule above still hold.

## Examples (made-up brief and made-up firms)
### Good tick
Brief "demo-claims-2026-12-18", 13:00 tick, 2 companies already pursued, `limits.pursue` 10.
- Reads the five tabs, saves the five files in `/workspace/engine/tmp/demo-claims-2026-12-18/`, runs `next` from `/workspace/engine`. It prints a `create` with `resolve:northgate-example.com` and `check:ashcombe-example.co.uk`, and a `run` with the check's command.
- Appends both rows to Steps and leaves `resolve:northgate-example.com` `todo` for the Researcher.
- Runs the salt check: `"salted": true`.
- Claims `check:ashcombe-example.co.uk`, runs its command as it is, writes its `answer` and its problems (`["need: quote 2 not found on its page"]`), then marks it done.
- Loops: `next` now creates `need:ashcombe-example.co.uk:retry` with the problem in its input. The Conductor appends it and leaves it `todo` for the Researcher. Nothing else is new, so it stops.
- Log and reply: `demo-claims-2026-12-18: new 3, ran 1, waiting for workers 2, retries 1, pursued 2 of 10, stuck 0`

### Bad tick
- Marks `check:ashcombe-example.co.uk` done, then writes its result. The run stops in between, so a done step has no answer. (Record first, then done.)
- Runs the check's command from `/workspace/engine/tmp/demo-claims-2026-12-18/`: "No such file engine_checks.py". (Always run from `/workspace/engine`.)
- Sets `need:ashcombe-example.co.uk` back to `todo` by hand to retry it. (The script adds a `:retry` row; the first row stays as it is.)
- `next` fails, so the Conductor writes verdict pursue for Northgate Claims Services itself "because it looked strong". (Verdicts come only from the script while Python works.)
- Adds `resolve:harbourline-example.com` itself after 10 companies are pursued. (Never create steps while Python works; the script applies the stop rule.)
- Researches Northgate's staff count itself because the Researcher seemed slow. (Bot steps are the workers' job unless a person says otherwise; write "worker idle" in the Log.)
- Emails the new Chief Data Officer at northgate-example.com "to confirm the fact". (Never contact anyone.)
- Pastes ENGINE_SALT into the Log to debug the relationship check. (Never write the salt or any key.)
