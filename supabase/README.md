# Supabase backend (optional, one paste)

The engine works with the Google Sheet alone. Add Supabase only if you want the export tables and the outreach queue in a database.

## 1. Create the tables
1. Open your Supabase project and go to **SQL Editor**.
2. Paste the whole of [`schema.sql`](schema.sql) and click **Run**.
3. It is safe to run again: every statement is `create ... if not exists`, `create or replace` or idempotent `alter`.

It creates:

| Object | Kind | Written by | Read by |
|---|---|---|---|
| `engine_companies` | table | Conductor (`push-export`) | Social tracker, Signals router |
| `engine_people` | table | Conductor (`push-export`) | Outreacher, Collateral desk |
| `engine_claims` | table | Conductor (`push-export`) | Collateral desk, Learner |
| `engine_touches` | table | Outreacher, Simulated prospect | Signals router, Learner |
| `engine_ready` | table | rules layer | Outreacher |
| `abm_top_set` | table | rules layer | Conductor overviews |
| `engine_step_zero` | table | Step Zero sync | Conductor, Inbound desk |
| `engine_ready_due`, `engine_ready_sample` | views | | Outreacher |
| `engine_touch_history`, `engine_learning_weekly` | views | | Signals router, Learner |

## 2. Map the export to the tables
Copy `engine/supabase_map.example.json` to `engine/supabase_map.json` and set:

```json
{
  "export-companies": {"table": "engine_companies", "on_conflict": "brief_id,source_id"},
  "export-signals":   {"table": "engine_claims", "on_conflict": "brief_id,company_source_id,person_source_id,type,source_url,quote_hash", "quote_hash": true},
  "export-people":    {"table": "engine_people", "on_conflict": "brief_id,source_id"}
}
```

Keep the other keys (`rename`, `constant`, `drop`) from the example. `constant` adds `brief_id` to every row.

## 3. Add the secrets yourself
Put these in your secret store or environment, never in chat, files or the sheet:
- `SUPABASE_URL`: `https://<your-project>.supabase.co`
- `SUPABASE_ANON_KEY`: optional public anon key
- `SUPABASE_ENGINE_KEY`: the service-role or secret key the engine uses to write

## 4. Security
Row Level Security is on for every table and no policies are added, so the anon key cannot read or write. The engine key bypasses RLS. Add policies only if you deliberately want wider access.

## 5. Check
```bash
cd engine && python3 engine_checks.py pull --table engine_companies --out tmp/pull-companies.json
```
It prints a row count only, never the key.
