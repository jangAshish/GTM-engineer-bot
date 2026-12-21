---
name: note
description: >-
  Write one LinkedIn connection note, under 200 characters, in the sender's
  voice, resting on the person's dated fact, plus the send window in the
  person's own time zone. No pitch, no product claims, no meeting ask. Nothing
  is sent; a person reads the note and decides.
---
# Note: a LinkedIn connection note, and when to send it

## When to use
- A row in tab Steps with `type` note and `status` todo. Its step_id is `note:<person_id>`; its subject is the
  person's id.
- After the person's fact step.

## What you get
- The person, from the row's `input` or tab People: name, title, kind, location, `sample` and the firm's domain.
- From tab Steps: the profile answer (`profile:<person_id>`) and the fact answer (`fact:<person_id>`).
- From tab Companies: the firm's legal name and head office country (`hq_country`); if they aren't there, the
  answer of step `resolve:<domain>` in tab Steps.
- From tab Brief: the kind of firm. The brief also describes the product: never put any of that in the note.
- The row's `problems`: on a retry, why the last note failed. Fix each one.

## Tools
- The Google Sheet: tabs Brief, Companies, People, Steps and Log.
- The `send-windows` skill (send-windows.md), for the time zone.
- No browser. The note uses only the fact already found and checked.

## Steps
1. Claim the row: `status` claimed, `claimed_by` your bot's name, `claimed_at` now. Only then start. A row claimed
   more than 20 minutes ago may be claimed again.
2. When to write no note (answer `note` "" and still fill `send_window`):
   - the profile answer says `still_in_role` "no";
   - the fact answer's `fact` is "", or it has no `url`, no `quote`, or a `date` more than 180 days before today.
   No fact, no note: a person decides later whether to write one by hand.
3. Write the note as one short paragraph, in this order:
   - "Hi <first name>,": the first name only, without " (sample)".
   - One sentence on the fact, in the source's own terms, with the month: "I saw Quillmere opened a claims service
     centre in Leeds in November."
   - At most one short sentence on why you'd like to connect, about their kind of work, never about what you sell.
     For a user, their team's daily work ("I'm interested in how operations teams organise their work as they
     grow."). For a decision maker, the firm's direction ("I'm interested in how firms like yours organise
     operations as they grow."). Two people at one firm get different lines.
   - "Would be glad to connect."
4. Count the characters, spaces included: it must be under 200. If you can run code, use `len()` on the exact
   text; if not, count twice. Aim for 120 to 190.
5. Check the note against every rule and every guardrail below. Rewrite until it passes all of them.
6. Send window: look up the person's location in the `send-windows` skill (for a made-up person, the firm's head
   office country). `days` is "Tue-Thu" and `hours` "12:00-16:00", in the person's own time.
7. Write the JSON into `answer`, THEN set `status` done and `done_at`. If the sheet or the input is broken, set
   `status` failed and add a Log row (`who` your bot's name, `what` "failed", `detail` one plain line).

## Answer
```json
{"note": "", "send_window": {"tz": "Europe/London", "days": "Tue-Thu", "hours": "12:00-16:00"}}
```
JSON only, exactly these keys, no prose around it. `note` "" means: do not send.

## Rules
Voice:
- First person, as the sender: humble, polite, plain and short. British spelling. One paragraph, no line breaks.
- No exclamation marks, emojis, hashtags, links or signature (LinkedIn shows who sent it).
- Say nothing about the sender beyond why you'd like to connect: no city, job title, history or experience.

What it says:
- It rests on the dated fact. Say it the way the source does: the same verb, nothing added about size or results
  ("major", "huge", "transformed").
- No pitch: don't name the product, don't describe what you sell or what it does, no "we help".
- No ask beyond connecting: no call, meeting, demo, "quick chat", "quick question" or request for a reply.
- Name only the person (first name) and their firm. Never a colleague, customer, partner or rival.
- Don't grade their work: no "great", "impressive", "bold", "smart", "spot on", "inspiring", "a model of". A
  plain "congratulations" on their own news is fine.
- Don't tell them what they know or feel: no "you'll know", "as you know", "I'm sure you", "you must be".
- Don't praise a colleague's new role, least of all to someone whose job it overlaps (no "congratulations on the
  new Chief AI Officer" to a CIO).
- Don't quote a job advert. Don't mention anything they didn't publish, or how you found them ("I noticed you
  viewed", "our records").
- Don't call anything "a question" unless they asked one.
- No filler: "I came across", "hope this finds you well", "reach out", "touch base", "pick your brain", "synergy",
  "excited", "thrilled".

The guardrails that apply to a connection note (from the outreach guardrails). A note makes no product claim, so
most are met by saying nothing about the product:

| Guardrail | In a connection note |
|---|---|
| G01 | No prices, costs or savings ("save", "% saving", "per seat"). |
| G02 | No timelines ("live in", "within weeks", "by January"). |
| G03 | No meeting notes, meeting summaries, transcripts or call notes. |
| G04 | No certifications or compliance status (SOC 2, ISO 27001, GDPR, HIPAA, "certified"). |
| G05 | No customer names, and no "firms like X use us". |
| G06, G07 | Nothing unshipped and nothing "unique": in fact, no product feature at all. |
| G08, G09 | No rivals: don't name Copilot, Claude, ChatGPT or any other tool, don't compare, no "replace" or "switch". |
| G10 | Lead with their own news (the trigger), never with control, privacy or where it runs. |
| G11, G12 | No "open source", "open" on its own, "your cloud", "sovereign", "never leaves", "air-gapped". |
| G13 | No trial, credits, sign-up or "buy it on its own". |
| G14 | No market statistic, and no number from a study. |
| G15 | The fact has its dated source page, checked, inside six months (180 days). |

Every note still needs a Claude or human check against all 15 guardrails before anyone sends it. The engine never
sends anything.

## Examples (made-up firm: Quillmere Brokers, head office United Kingdom; made-up person: Rowan (sample), Operations Manager; the fact is the fact skill's good example, dated 2026-11-12)
Good (177 characters):
```json
{"note": "Hi Rowan, I saw Quillmere opened a claims service centre in Leeds in November. I'm interested in how operations teams organise their work as they grow. Would be glad to connect.", "send_window": {"tz": "Europe/London", "days": "Tue-Thu", "hours": "12:00-16:00"}}
```

Bad (208 characters):
```json
{"note": "Hi Rowan (sample)! Huge congrats on Quillmere's bold new Leeds centre, spot on. You'll know how much time claims teams lose. We help brokers save 30% with our AI, live in two weeks. Free for a call next week?", "send_window": {"tz": "GMT", "days": "Mon-Fri", "hours": "13:30-17:00"}}
```
Why it's bad: over 200 characters; "(sample)" left in; an exclamation mark; it grades their work ("bold", "spot
on"); "You'll know"; a pitch with a saving (G01) and a timeline (G02); a meeting ask; and the send window uses an
abbreviation and India-time hours instead of the default in the person's own time.
