---
name: people
description: >-
  For a company the engine is pursuing, find one decision maker and one user,
  with titles from the brief and a public source for each. In demo mode (the
  brief says demo_mode "yes", the hackathon rule) write made-up people marked
  "(sample)", never a real person's name.
---
# People: one decision maker and one user per pursued company

## When to use
- A row in tab Steps with `type` people and `status` todo. Its step_id is `people:<domain>`; its subject is the
  company's domain.
- The conductor opens this step only after the company's verdict is pursue.

## What you get
- The row's `input` (JSON). Anything missing there, read from the sheet:
  - tab Brief, the row with this `brief_id`: `demo_mode`, `decision_maker_titles`, `user_titles`, `regions`,
    `limits.people_per_firm`.
  - tab Companies, the row with this domain: legal name, website, head office country (`hq_country`), the reason
    for the verdict. Anything not there is in the answer of step `resolve:<domain>` in tab Steps.
- The row's `problems`: empty the first time. On a retry it lists why the last answer failed: fix each one.

## Tools
- The Google Sheet: tabs Brief, Companies, Steps and Log.
- Grok Bot's browser (web search and public pages): real mode only. Demo mode needs no browsing.

## Steps
1. Claim the row: set `status` claimed, `claimed_by` your bot's name and `claimed_at` the time now. Only then start.
   A row claimed more than 20 minutes ago may be claimed again.
2. Read the brief and the company (above).
3. How many people: `limits.people_per_firm` (2 if missing). With 2, one decision maker and one user. With 1, the
   decision maker only. With more, alternate, decision maker first.
4. **Demo mode** (`demo_mode` "yes"): write made-up people. Do not search for anyone.
   - `name`: one first name from this list, then " (sample)": Avery, Blake, Casey, Drew, Emerson, Finley, Harper,
     Jordan, Kai, Logan, Morgan, Parker, Quinn, Reese, Riley, Rowan, Sage, Sasha, Skyler, Taylor. A different name
     for each person at the firm. No surname. Never a name you saw on a page.
   - `title`: copied exactly from the brief: the decision maker's from `decision_maker_titles`, the user's from
     `user_titles`. Pick the title that best suits this kind of firm; if unsure, the first in the list.
   - `kind`: "decision_maker" or "user".
   - `linkedin_url` "", `source_url` "", `sample` "yes".
   - `location`: the firm's head office country from tab Companies, or "" if it is unknown.
5. **Real mode** (`demo_mode` "no"), only on a private record (a sheet shared with the team only, never in a demo):
   - Search the firm's own pages first: leadership, management, team, about, people, news and press releases.
     Then public pages that name the person at this firm: a trade article, an interview, an industry body, a
     conference speaker page.
   - Decision maker: the most senior person whose title matches, or comes closest to, `decision_maker_titles`. If
     the firm has offices in several countries, prefer someone in one of the brief's `regions`.
   - User: a manager or team lead whose title matches, or comes closest to, `user_titles`: someone whose team
     would use the product every day.
   - `name` and `title` exactly as the source page shows them. `source_url`: the page you opened that names this
     person with this title at this firm.
   - `linkedin_url`: only if a public page you opened links to it, or a search result shows it for this name at
     this firm. Copy the link; don't open it. Otherwise "". Never open linkedin.com pages (anything there waits for
     a person's yes), never sign in to LinkedIn, never use anyone's LinkedIn account.
   - `location`: the city and country the page gives (for example "Leeds, United Kingdom"), else the firm's head
     office country.
   - `sample` "no".
   - Leave a person out rather than guess. If no page names a fitting user, return the decision maker only. If no
     one fits, answer `{"people": []}`.
6. Check the answer against the Rules. Write the JSON into the row's `answer`, THEN set `status` done and `done_at`.
   Record first, then done.
7. If the sheet or the input is broken and you cannot answer at all, set `status` failed and add a Log row
   (`who` your bot's name, `what` "failed", `detail` one plain line). "Nobody found" is not a failure: `{"people": []}` is a finished answer.

## Answer
```json
{"people": [{"name": "", "title": "", "kind": "decision_maker|user", "linkedin_url": "", "location": "", "source_url": "", "sample": "yes|no"}]}
```
- JSON only, exactly these keys, no prose around it. Decision maker first.
- The conductor turns each person into a row in tab People (ids like `p-example-com-1`) and opens their profile,
  fact and note steps. Write only this step's row.

## Rules
- Demo mode: never a real person's name, even a public one. Every name ends " (sample)". `linkedin_url` and
  `source_url` are "", `sample` is "yes".
- Real mode only on a private record. Public pages only. Never sign in anywhere, never use a CRM, never contact
  anyone.
- Only these details about a person: name, title, a public profile link, city and country. Never an email address,
  phone number, home address, photo or age.
- Titles: demo mode copies the brief's titles exactly; real mode copies the source page's title exactly.
- Nobody from a parent, sister or partner company unless it is the same legal firm. Nobody who works at Lyzr.
- Never name a Lyzr customer, deal or CRM record.
- At most `limits.people_per_firm` people. Never invent someone to fill a slot in real mode.

## Examples (made-up firm: Quillmere Brokers, quillmere.example, head office United Kingdom)
The brief says: `demo_mode` "yes"; `decision_maker_titles` ["Chief Operating Officer", "Head of Operations"];
`user_titles` ["Operations Manager", "Account Executive"]; `people_per_firm` 2.

Good:
```json
{"people": [{"name": "Avery (sample)", "title": "Chief Operating Officer", "kind": "decision_maker", "linkedin_url": "", "location": "United Kingdom", "source_url": "", "sample": "yes"}, {"name": "Rowan (sample)", "title": "Operations Manager", "kind": "user", "linkedin_url": "", "location": "United Kingdom", "source_url": "", "sample": "yes"}]}
```

Bad:
```json
{"people": [{"name": "Jordan Quillfeather", "title": "VP Ops", "kind": "manager", "linkedin_url": "https://www.linkedin.com/in/jordan-quillfeather", "location": "Leeds", "source_url": "", "sample": "no", "email": "jordan.q@example.com"}]}
```
Why it's bad: a full, real-looking name in demo mode, without "(sample)"; a LinkedIn link in demo mode; "VP Ops" is
not a title from the brief; "manager" is not a kind; `sample` "no"; an extra key holding an email address; and one
person where the brief asks for two.
