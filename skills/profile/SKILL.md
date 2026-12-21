---
name: profile
description: >-
  Check that a person is still in their role at the firm, from a public page
  dated within the last six months (180 days). In demo mode, or for a made-up
  (sample) person, the answer is always "unclear" with no url.
---
# Profile: is the person still in the role?

## When to use
- A row in tab Steps with `type` profile and `status` todo. Its step_id is `profile:<person_id>`; its subject is
  the person's id.
- The first step for each person, after the people step.

## What you get
- From the row's `input`, or tab People (the row with this person_id): name, title, kind, location,
  `linkedin_url`, `source_url`, `sample` and the firm's domain.
- From tab Brief: `demo_mode`. From tab Companies: the firm's legal name and website.
- The row's `problems`: on a retry, why the last answer failed. Fix each one.

## Tools
- The Google Sheet: tabs Brief, Companies, People, Steps and Log.
- Grok Bot's browser (web search and public pages): real mode only.

## Steps
1. Claim the row: `status` claimed, `claimed_by` your bot's name, `claimed_at` now. Only then start. A row claimed
   more than 20 minutes ago may be claimed again.
2. **Demo mode** (`demo_mode` "yes"), or `sample` "yes": the person is made up, so do not search. Answer:
   `{"still_in_role": "unclear", "title_now": "", "url": ""}`
3. **Real mode**, for a real person:
   - Open the person's `source_url` again. Then search for the person's name together with the firm's name.
   - A page counts only if it is public, names this person at this firm, and is either dated within the last 180
     days (a news story, press release, interview, the firm's own report, a conference page for an event in that
     window) or the firm's own live leadership or team page (it shows the present).
   - "yes": a page that counts shows them at this firm in this role, or the same job with small wording changes
     ("Head of Operations, UK" for "Head of Operations"). `title_now`: the title exactly as that page shows it.
   - "no": a page that counts says they left, retired or moved firm (`title_now` ""), or shows them at this firm in
     a different job (`title_now`: the new title, so a person can decide whether they still fit).
   - "unclear": no page counts, or the pages disagree. `title_now` "" and `url` "".
   - `url`: the one page that decided it, and only a page you opened.
4. Check the answer against the Rules. Write the JSON into `answer`, THEN set `status` done and `done_at`.
5. If the sheet or the input is broken, set `status` failed and add a Log row (`who` your bot's name, `what`
   "failed", `detail` one plain line). "Couldn't tell" is not a failure: it is "unclear".

## Answer
```json
{"still_in_role": "yes|no|unclear", "title_now": "", "url": ""}
```
JSON only, exactly these keys, no prose around it.

## Rules
- "unclear" is an honest answer. Never guess "yes".
- These never count: a page older than 180 days, an undated page (except the firm's own live team page),
  people-search and data-broker sites, copied or cached profiles, and LinkedIn (don't open linkedin.com pages:
  anything there waits for a person's yes; never sign in or use anyone's account).
- Copy `title_now` exactly from the page.
- Never contact the person or the firm to check. Never use a CRM.
- Never name a Lyzr customer, deal or CRM record.
- An answer of "no" stops the note: the note step writes no note for someone who has left.
- Write only this step's row.

## Examples (made-up firm and people; the page is invented for the example)
Good (real mode, private record). Taylor Brennock, Head of Client Service at Brackenfold Fund Services
(brackenfold.example). Today is 2026-12-18. The firm's news page, dated 2026-10-02, says "Taylor Brennock, Head of
Client Service, will lead the new client team in Jersey."
```json
{"still_in_role": "yes", "title_now": "Head of Client Service", "url": "https://www.brackenfold.example/news/jersey-client-team"}
```

Bad (demo mode). The person is "Avery (sample)", Chief Operating Officer at Quillmere Brokers:
```json
{"still_in_role": "yes", "title_now": "COO", "url": "https://www.linkedin.com/in/avery"}
```
Why it's bad: Avery is made up, so the answer must be "unclear" with `title_now` and `url` ""; "yes" is a guess;
LinkedIn never counts; and "COO" was not copied from any page.
