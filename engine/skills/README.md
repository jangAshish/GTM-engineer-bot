---
name: skills-index
description: Index of the account engine's skill files on Grok Bot. Says what each skill does, which step type uses it and which bot loads it. Read it to find the right skill for a Steps row.
---

# The engine's skills: an index

Each step of the engine is one skill file. A bot takes a row in tab Steps, opens the skill named after the row's `type` (`skills/<type>.md`) and follows it. Code steps have no skill file: `engine_checks.py` does them (or, only when Grok Bot has no Python, the Checker bot with `checker.md`).

To teach a skill: attach the file in the bot's chat, or say "Read /workspace/engine/skills/<file> and save it as a skill called <name>".

## The bots
| Bot | Skills it loads | Its job |
|---|---|---|
| Conductor | conductor (and checker, taught for the fallback) | Runs the tick: reads the sheet, asks `engine_checks.py next` what comes next, adds the steps, runs the code steps, writes the results |
| Researcher | plan, find, resolve, gate, need, redteam | Finds firms and checks them |
| Enricher | people, profile, fact, note, send-windows | Finds people at pursued firms and writes their notes |
| Checker (fallback only) | checker | Does the code steps by hand when Grok Bot has no Python. Weaker, and flagged |

## Skill files, in the order the engine uses them
| File | Step type | Bot | What it does |
|---|---|---|---|
| `conductor.md` | every tick | Conductor | Keeps the engine moving: read the sheet, run `next`, add steps, run code steps, write results, apply the claim, retry and stop rules. Never contacts anyone. |
| `plan.md` | plan (one per brief) | Researcher | Turns the brief into 8 to limits.queries search queries across five finders (news, web, jobs, list, partners), covering every kind and every signal. |
| `find.md` | find (one per query, all at once) | Researcher | Runs one query in the browser and returns up to limits.candidates_per_query firms (not articles, vendors or the seller), each with url, page date and a copied snippet. |
| `resolve.md` | resolve | Researcher | The firm's legal name, domain, website, HQ country, staff count with its source and quote, whether it trades, and its parent. |
| `gate.md` | gate | Researcher | Whether it is the right kind of firm, and each gate question answered with a url and an exact quote. |
| `need.md` | need | Researcher | Which needs are lit, each with a dated quote, and the freshest why-now signal. |
| `redteam.md` | redteam | Researcher | Tries to break the fit and need claims, and says whether they hold. |
| `checker.md` | dedupe, relationship, check, verdict, listcheck, export | Checker (fallback only) | The code steps by hand, when there is no Python. |
| `people.md` | people (pursued firms only) | Enricher | One decision maker and one user with the brief's titles; made-up "(sample)" people in demo mode. |
| `profile.md` | profile | Enricher | Whether the person is still in the role, from a page dated within 180 days; "unclear" for sample people. |
| `fact.md` | fact | Enricher | One dated public fact about the person or their team, within 180 days (a fact about the firm in demo mode). |
| `note.md` | note | Enricher | A connection note under 200 characters, resting on that fact, plus the send window. Never sent. |
| `send-windows.md` | reference for note | Enricher | A person's location to a time zone, and the default window: Tue to Thu, 09:00 to 11:00 their time. |

## Code steps (no skill file: `engine_checks.py`)
- `next`: what to add and what to run on each tick.
- `dedupe`: merges every find into tab Candidates, one row per domain, capped at limits.candidates.
- `relationship`: the salted hash of the domain against the brief's exclusions. A match is dropped as "existing Lyzr relationship". Nobody is ever named.
- `check`: fetches every url, finds every quote on its page, and checks the why-now date is within fresh_days.
- `verdict`: drop, hold, pursue or watch, by the rules in CONTRACTS.md, with a one-sentence reason.
- `listcheck`: the person is not already active in another brief.
- `export`: pursued and watched companies, their people and their dated facts, in Kunj's columns (tabs Export Companies, Export People, Export Signals).

## The order
plan, then find (all at once), then dedupe. Then for each company, in order: resolve, relationship, gate, need, check, redteam, verdict (no new companies once limits.pursue are pursued). Then for each pursued company: people, and for each person, in order: profile, fact, note, listcheck. Then export. Companies and people run at the same time; the steps inside one company or one person run in order.

A bot step whose answer fails its checks gets one retry, as a new row `<type>:<subject>:retry` (its input has `attempt` 2, the `problems` and the `previous_answer`). A second failure ends that company at hold.

## Every skill file has the same parts
A top block with `name:` and `description:`; When to use; What you get; Tools; Steps; Answer (the exact JSON shape from CONTRACTS.md); Rules; one good and one bad example with made-up firms.

## Rules every skill shares
- JSON only, in the exact shape, no extra keys, no prose around it.
- Quotes copied exactly from the public page at their url, under 300 characters. No page opened: url and quote "".
- Dates YYYY-MM-DD. Unknown facts are "unclear", never guessed.
- Claim first (claimed, claimed_by, claimed_at), then work. Record first (answer), then done. A claim older than 20 minutes may be taken again.
- Never name a Lyzr customer, deal or CRM record. No CRM data on Grok Bot.
- Never contact anyone and never send anything.
- Never write a key, a password or the salt into a skill, the sheet, a file, a chat or the Log.
