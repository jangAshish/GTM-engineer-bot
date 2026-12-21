---
name: find
description: A finder. Runs ONE search query from the plan with Grok Bot's own browser, opens the pages, and returns up to limits.candidates_per_query candidate FIRMS of the brief's kinds (not articles, not vendors selling AI, not the seller), each with the page url, the page's own date and a snippet copied from the page. Use for each Steps row of type find; all finders run at the same time.
---

# find: one query in, candidate firms out

## When to use
- A Steps row with `type` = `find` and `status` = `todo`. Its `subject` is the query_id, so its step_id is like `find:q03`.
- One row, one query. Many finders work at the same time, each on its own row. Never take a second row while you hold one.

## What you get
- The Steps row: `step_id | brief_id | type | subject | status | claimed_by | claimed_at | input | answer | problems | created_at | done_at`
- `input` is JSON text with the query and what you need from the brief, for example:
  `{"brief_id": "...", "query_id": "q03", "finder": "news", "kind": "claims-administrators", "kind_label": "Third-party claims administrators", "kind_describe": "...", "signal": "new-ai-leader", "signal_label": "A new head of AI or data", "fresh_days": 180, "query": "...", "regions": ["United Kingdom", "United States"], "size_min": 200, "size_max": 50000, "held_industries": [], "max_candidates": 8, "today": "2026-12-18"}`
  - `max_candidates` is your cap (the brief's `limits.candidates_per_query`; 8 if missing).
  - If `input` holds only the query (or only the query_id), take the rest from the answer of the row `plan:` and the brief's row in tab Brief.
- A retry: the step_id ends `:retry`, and `input` also holds `"attempt": 2`, `problems` (what the checks found) and `previous_answer`. Fix every problem; keep the candidates that were right.
- If you are handed the input and a set of pages directly (no sheet, no browser), skip steps 1, 3 and 12: use only those pages, use only their urls, and reply with the answer JSON only.

## Tools
- Grok Bot's browser: a search engine, and opening public pages. Never sign in anywhere.
- The Google Sheet: read tab Brief and the `plan:` row, write your own row in tab Steps.

## Steps
1. **Claim.** Re-read the row. Go on only if `status` is `todo`, or `claimed` with `claimed_at` more than 20 minutes ago. Set `status` = `claimed`, `claimed_by` = your bot name, `claimed_at` = now. Re-read the row: if `claimed_by` is not you, stop.
2. **Read** the query, its finder, kind and signal, and the brief.
3. **Search** the query exactly as written. Read the first two pages of results. If nothing fits, try ONE variation (other trade words for the kind, or for the event). No more than that.
4. **Open** the pages that look like they name firms of the kind, about 12 pages at most. Judge from the page itself, never from the search result line.
5. **Keep a firm only if all of these are true** (the keep test):
   - it does the kind's work for its own clients (read `kind_label` and `kind_describe`);
   - it is based in, or clearly works in, one of the brief's regions;
   - its main business is not selling AI, software, data or automation (as a product or as a service), and it is not the seller (Lyzr) or the maker of the brief's product. A firm of the brief's kind that also offers some AI services is fine here: later steps judge it;
   - it is not the publisher, the job board, a recruiter, a trade body, a regulator or an award organiser;
   - it is not in one of the brief's `held_industries`;
   - nothing on the page shows it is far outside `size_min` to `size_max` (a 15-person shop, or a 300,000-person bank). Exact staff numbers come later, in the resolve step.
   For a `news` or `jobs` query, the page should be about the signal's event at that firm itself (not at its client or its vendor). For a `list` or `web` query, the firm only needs to pass the keep test.
6. **Domain.** Find the firm's own website: from a link on the page, or one search for the firm's name. Write it bare and lowercase: `northgate-example.com` (no `https://`, no `www.`, no path). If one search does not confirm it, leave the firm out: the merge step needs the domain.
7. **Date.** The date the page itself shows (published, posted or last updated), as YYYY-MM-DD. No date on the page: "". Never use the search engine's date ("2 weeks ago"), and never guess.
8. **Snippet.** Copy it exactly from the page: the sentence that names the firm and shows the kind or the event. Under 300 characters. Cut at a word end; never reword.
9. **Kind.** The query's `kind` id. If the page clearly shows the firm is another of the brief's kinds and you can see the brief's kind ids (tab Brief), use that id; otherwise leave the firm out. Never invent a kind id: the checks reject it.
10. **One row per firm.** If the same firm is on two of your pages, keep the page with the event (news or jobs), or else the newest page.
11. **Stop** at `max_candidates` firms. Put the best first: the clearest kind fit and the freshest event at the top.
12. **Record, then done.** Write the answer JSON into `answer`, then set `status` = `done` and `done_at` = now.
    - Nothing passes the keep test: answer `{"candidates": []}` and mark done. An empty answer is a fine answer.
    - The browser does not work at all: set `status` = `failed`, write one line in tab Log, leave `answer` empty. Never make up firms.

### Tips by finder
- **list:** one ranking page can give all your candidates. Open each firm's site only to confirm its domain.
- **news:** the firm's own press release, a stock exchange notice or an SEC filing (EDGAR full-text search) beats trade press. The event must happen at the firm itself.
- **jobs:** the firm's own careers page first. Job boards such as LinkedIn, Indeed and Glassdoor need a log-in or block scripts, so later checks can't re-read them: use one only to learn the firm's name, then find the post on the firm's own site. Skip posts by recruiters for a "confidential client" (no firm named). The date is the posting date shown on the post.
- **partners:** in a consultancy's or outsourcer's client story, or a trade body's member list, the CLIENT or MEMBER is the candidate, never the partner. A software vendor's customer story usually means the client has already chosen its tool: keep the client, and copy the sentence that says what it bought.
- **web:** trade directories and the firm's own "about us" page. The firm's own page is the best url.

## Answer
JSON only, this exact shape, no extra keys:
```json
{"candidates": [{"name": "...", "domain": "example.com", "kind": "<kind id>", "url": "...", "date": "YYYY-MM-DD or ''", "snippet": "under 300 chars"}]}
```
- `url`: the page you opened where the firm appears (the article, list, job post or the firm's own page).
- `domain`: the FIRM's own website, never the article's site.
- `date`: "" when the page shows none.

## Rules
- JSON only, in the exact shape above, no extra keys, no prose around it.
- Every snippet is copied EXACTLY from the public page at its url, under 300 characters. If you did not open the page, leave the firm out.
- Dates as YYYY-MM-DD; unknown "". Never guessed. Anything you are not sure of is "unclear" in later steps; here, if a firm's kind or domain is unclear, leave it out.
- Firms only: never an article, a publisher, a vendor selling AI, an AI consultancy or the seller itself.
- Public pages only. Skip anything behind a login or a paywall. Never use the seller's own site or its case studies as a source.
- Never write whether a firm is or is not a Lyzr customer. Never name a Lyzr customer, deal or CRM record. The relationship check does that in code, without names.
- Never contact anyone: never sign in, fill a form, apply for a job, subscribe, start a chat or click "contact us". Never send anything.

## Examples (made-up brief, made-up firms)
The query: `{"query_id": "q03", "finder": "news", "kind": "claims-administrators", "signal": "new-ai-leader", "query": "claims administrator appoints \"chief data officer\" 2026 UK"}`. The brief's kinds are `claims-administrators` and `insurance-brokers`; regions United Kingdom and United States; `limits.candidates_per_query` 8.

### Good
```json
{"candidates": [
 {"name": "Northgate Claims Services", "domain": "northgate-example.com", "kind": "claims-administrators", "url": "https://www.northgate-example.com/news/northgate-appoints-chief-data-officer", "date": "2026-10-14", "snippet": "Northgate Claims Services, the UK third-party claims administrator, has appointed its first Chief Data Officer to lead data and AI across its 1,400-strong team."},
 {"name": "Ashcombe Claims Management", "domain": "ashcombe-example.co.uk", "kind": "claims-administrators", "url": "https://www.claimsweekly-example.co.uk/people/ashcombe-hires-data-chief", "date": "2026-09-02", "snippet": "Ashcombe Claims Management has hired a head of data and automation as it modernises claims handling across its 22 UK offices."}
]}
```
Why it passes: two firms of the brief's kind, each with its own bare domain; the urls are the pages that were opened; the dates are the ones the pages show; the snippets are copied word for word and are under 300 characters; under the cap of 8.

### Bad
```json
{"candidates": [
 {"name": "Claims Weekly", "domain": "claimsweekly-example.co.uk", "kind": "claims-administrators", "url": "https://www.claimsweekly-example.co.uk/people", "date": "2026-12-18", "snippet": "People moves this week"},
 {"name": "Brightwave AI", "domain": "brightwave-example.ai", "kind": "claims-administrators", "url": "https://www.brightwave-example.ai/customers", "date": "", "snippet": "Brightwave AI sells claims automation agents to TPAs."},
 {"name": "Northgate Claims Services", "domain": "https://www.northgate-example.com/news", "kind": "claims", "url": "", "date": "2026-12-01", "snippet": "Northgate is probably a big TPA that is investing in AI."}
], "comment": "found 3"}
```
Why it fails:
- Claims Weekly is the publisher, not a claims administrator. The date is today's date, not the page's.
- Brightwave AI is a vendor selling AI, not a buyer.
- Northgate's domain has `https://www.` and a path; "claims" is not a kind id in the brief; the url is empty although a page was used; the date was guessed from the search result; the snippet is a guess in the finder's own words, not copied from a page.
- The extra key "comment" breaks the shape.
