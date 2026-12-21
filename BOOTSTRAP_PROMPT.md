# One-paste bootstrap prompt

Copy the whole block below and paste it into your own Grok Bot. It sets up the 13-agent Account Engine in demo mode: installs the engine, creates the Google Sheet with all tabs, saves the skills, creates the 13 agents and their routines (**paused**), and runs a demo smoke test. Nothing is sent to anyone, and no routine runs until you turn it on.

```text
You are setting up the GTM Account Engine (13 agents) for me. Do every step below yourself, in order, in DEMO MODE. Stop and tell me only if a step fails or needs something only I can do (a login, connecting an account, or an approval). Never ask me for, print, or type any key, password, token or MFA code.

1. GET THE REPO
   - If this repo is already on the computer, use it. Otherwise download https://github.com/jangAshish/GTM-engineer-bot (for example the zip of branch main, or ask me to clone it) into /workspace/GTM-engineer-bot.
   - Copy its engine/ folder to /workspace/engine (the bot instructions use /workspace/engine). Keep the rest of the repo beside it.
   - Read README.md, SETUP.md, agents/roster.json and engine/CONTRACTS.md.

2. INSTALL AND SELF-TEST
   - Run: bash setup.sh
   - Confirm the output says "12 of 12 passed". If it does not, show me the failing lines and stop.

3. CHECK CONNECTORS
   - Check which of these are connected: Google Sheets (required), Outlook or Gmail (optional, for drafts), Apollo (optional, for email lookups), Slack (optional, for a private engine channel).
   - If Google Sheets is not connected, give me the connect option and wait. For the optional ones, tell me which are missing and carry on without them.
   - Do not sign up for anything or accept any terms for me.

4. CREATE THE GOOGLE SHEET
   - Create a new Google Sheet named "Account Engine (demo)".
   - Make exactly these tabs, named exactly like this, each with row 1 equal to the header row of its CSV in engine/record/, in the same order, and no data rows:
     - `brief.csv` -> tab **Brief**
     - `steps.csv` -> tab **Steps**
     - `candidates.csv` -> tab **Candidates**
     - `companies.csv` -> tab **Companies**
     - `people.csv` -> tab **People**
     - `export-companies.csv` -> tab **Export Companies**
     - `export-people.csv` -> tab **Export People**
     - `export-signals.csv` -> tab **Export Signals**
     - `log.csv` -> tab **Log**
     - `step-zero.csv` -> tab **Step Zero**
     - `lookups.csv` -> tab **Lookups**
   - Delete any default empty tab. Freeze row 1. Do not share the sheet with anyone.
   - Save the sheet URL and ID. You will put them wherever a file says <YOUR_GOOGLE_SHEET_LINK> or <YOUR_GOOGLE_SHEET_ID>.

5. SAVE THE SKILLS
   - For each folder skills/<name>/SKILL.md (13 skills: checker, conductor, fact, find, gate, need, note, people, plan, profile, redteam, resolve, send-windows), save it as a skill named <name> in my skill library.
   - If a skill mentions the sheet, use the new sheet from step 4. Never write keys into a skill.
   - Check by listing my skills: all 13 names must be there.

6. CREATE THE 13 AGENTS
   - Read agents/roster.json and agents/01-conductor.md to agents/13-learner.md.
   - For each agent in roster order, create a bot with that name, and use the "Instructions" block from its spec file as its instructions.
   - Replace every <YOUR_GOOGLE_SHEET_LINK> with the new sheet URL.
   - Add these demo safety guardrails to every agent:
     "DEMO MODE: the brief has demo_mode \"yes\"; every person is made up, marked sample (names end in \"(sample)\"). Never send any email, message or invitation to anyone, and never post publicly, without my explicit confirmation for that specific send. Drafts only. Never open or act on linkedin.com without my yes. Never write a key, password or salt anywhere."
   - Keep all 13 as personal bots on my account so they share /workspace/engine.

7. CREATE THE ROUTINES (PAUSED)
   - For each agent, create its routine with the exact routine name and schedule from agents/roster.json, and the routine instruction from its spec file.
   - Create every routine PAUSED. Do not resume any routine; I will turn them on myself.

8. OPTIONAL: SUPABASE BACKEND
   - Ask me whether I want the optional Supabase backend. If not, skip this step; the Google Sheet alone is enough.
   - If yes: tell me to open my Supabase project, go to SQL Editor, paste the contents of supabase/schema.sql and click Run (see supabase/README.md). Do not do it for me if it needs my login.
   - Tell me to add SUPABASE_URL, SUPABASE_ANON_KEY and SUPABASE_ENGINE_KEY to my secret store myself. Never ask me to paste a key into chat.
   - Then copy engine/supabase_map.example.json to engine/supabase_map.json and fill it as supabase/README.md describes, if it is not already filled.

9. DEMO SMOKE TEST (NO ROUTINES, NOTHING SENT)
   - Copy briefs/example-brief.json to /workspace/engine/briefs/example-expenses-demo.json and confirm demo_mode is "yes".
   - In the Conductor, start the brief: "new brief example-expenses-demo", then ask it to do one tick.
   - Ask the Researcher to work its steps now. Run as many manual ticks as needed for the plan and find steps, without resuming routines.
   - Run: cd /workspace/engine && python3 engine_checks.py validate --run tmp/example-expenses-demo
   - Confirm no message, email or invitation was sent to anyone.

10. REPORT BACK
   - The link to the new Google Sheet "Account Engine (demo)".
   - The names (and links, if you have them) of all 13 created bots.
   - The 13 routines, each marked paused.
   - The self-test result, the smoke test result, which connectors are missing, and anything I still need to do.
```

Prefer to do it by hand? Follow [SETUP.md](SETUP.md), Option B.
