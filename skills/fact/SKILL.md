---
name: fact
description: >-
  Find one dated public fact about the person or their team, from the last 180
  days, with the exact quote and its page. In demo mode (made-up people) a dated
  fact about the firm is fine. The note step builds the LinkedIn note on this
  fact.
---
# Fact: one dated public fact the note can rest on

## When to use
- A row in tab Steps with `type` fact and `status` todo. Its step_id is `fact:<person_id>`; its subject is the
  person's id.
- After the person's profile step.

## What you get
- The person, from the row's `input` or tab People: name, title, kind, location, `sample` and the firm's domain.
- The profile answer: the `answer` of step `profile:<person_id>` in tab Steps.
- The company: tab Companies (legal name, website) and the need step's answer (step `need:<domain>`), whose
  `why_now` may already hold a dated fact about the firm.
- From tab Brief: `demo_mode`. And today's date.
- The row's `problems`: on a retry, why the last answer failed (often "quote not found on its page"). Fix each one.

## Tools
- Grok Bot's browser: web search and public pages.
- The Google Sheet: tabs Brief, Companies, People, Steps and Log.

## Steps
1. Claim the row: `status` claimed, `claimed_by` your bot's name, `claimed_at` now. Only then start. A row claimed
   more than 20 minutes ago may be claimed again.
2. If the profile answer says `still_in_role` "no", answer all "" (below) and finish: no note goes to someone who
   has left.
3. Work out the oldest date allowed: today minus 180 days. On 2026-12-18 that is 2026-06-21.
4. Find the fact.
   - **Demo mode**, or a `sample` person: a dated fact about the FIRM. First try the company's `why_now` from step
     `need:<domain>`: if its date is on or after the oldest date and it is not a job advert, open its url and copy
     the quote again from the page itself. Otherwise search the firm's news and press pages for a dated item.
   - **Real mode**, for a real person: a fact about the person or their team. Something they said (an interview, a
     talk, an article they wrote), something their team did (a new office, a new service, a system rolled out, a
     team that grew or merged), or their own new role. Search the firm's news pages first, then trade press, with
     the person's name and the firm's name.
   - For a decision maker, prefer news about the firm's direction; for a user, news about their team's daily work.
5. A fact is usable only if all of these hold:
   - It is on a public page you opened, and the page shows a full date (day, month and year) on or after the oldest
     date. A page with only a month, or no date, does not count.
   - The quote is copied exactly from that page: one or two whole sentences, under 300 characters, no ellipsis,
     nothing added, nothing tidied. The checker fetches the page and looks for these exact words.
   - It is good or neutral news. Never layoffs, fines, lawsuits, data breaches, losses, illness, a death or
     anything personal.
   - It is not a job advert, and not a slogan or self-praise ("the leading broker in the North").
   - For a real person: not a colleague's new role that overlaps their own job (a new Chief AI Officer is a poor
     fact for the Chief Information Officer).
6. Write `fact` as one plain sentence in your own words, true to the quote: the same verb (opened, launched,
   rolled out, appointed), no adjectives, no claims about results, with the month and year. Under 200 characters.
7. `date`: the page's date as YYYY-MM-DD. `url`: that page. `quote`: the exact words.
8. Nothing usable: `{"fact": "", "url": "", "quote": "", "date": ""}`. That is a finished answer, not a failure.
9. Write the JSON into `answer`, THEN set `status` done and `done_at`. If the sheet or the input is broken, set
   `status` failed and add a Log row (`who` your bot's name, `what` "failed", `detail` one plain line).

## Answer
```json
{"fact": "", "url": "", "quote": "", "date": ""}
```
JSON only, exactly these keys, no prose around it.

## Rules
- One fact, dated on its page, inside 180 days, quote exact. If you did not open the page, `url` and `quote` stay "".
- Public pages only. Don't open linkedin.com pages (anything there waits for a person's yes), never sign in
  anywhere, never use a CRM, never contact anyone.
- Never name a Lyzr customer, deal or CRM record, and never use a fact that came from a private source.
- Don't stretch the source: if the page says the firm rolled out a partner's platform, don't write that it built one.
- Demo mode: the fact is about the firm, never about the made-up person (never "Avery said ...").
- Write only this step's row.

## Examples (made-up firm: Quillmere Brokers, quillmere.example; demo mode; today 2026-12-18; the person is Rowan (sample), Operations Manager)
Good:
```json
{"fact": "Quillmere Brokers opened a claims service centre in Leeds in November 2026.", "url": "https://www.quillmere.example/news/leeds-claims-centre", "quote": "Quillmere Brokers has opened a new claims service centre in Leeds, which will handle commercial claims for clients across the North of England.", "date": "2026-11-12"}
```

Bad:
```json
{"fact": "Quillmere is investing heavily in AI and built its own claims platform.", "url": "https://www.quillmere.example/careers/head-of-ai", "quote": "We are hiring a Head of AI to ... transform claims", "date": "2025-09-30"}
```
Why it's bad: a job advert; the date is more than 180 days old; the quote has an ellipsis, so it is not exact and
the checker will not find it; "investing heavily" and "built its own" claim more than the page says.
