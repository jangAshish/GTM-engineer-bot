# Brief schema

A brief is one JSON object (file `engine/briefs/<brief_id>.json`) and one row in tab **Brief** with the same keys; lists and objects are stored as JSON text.

| Key | Type | Required | Rules |
|---|---|---|---|
| `brief_id` | string | yes | Unique, lower-case with dashes, e.g. `example-expenses-demo`. |
| `product` | string | yes | Product id. |
| `product_summary` | string | yes | Two or three approved sentences: what it does, shipped jobs, for whom. |
| `kinds` | list of `{id, label, describe}` | yes | Target firm kinds. `describe` says what the firm sells and who pays. |
| `size_min`, `size_max` | integer | yes | Staff band. |
| `regions` | list of strings | no | Countries; empty = anywhere. |
| `held_industries` | list of strings | no | Industries never taken. |
| `decision_maker_titles` | list of strings | yes | Buyer titles. |
| `user_titles` | list of strings | yes | User titles. |
| `signals` | list of `{id, label, fresh_days}` | yes | Dated why-now events and how fresh they must be. |
| `gates` | list of `{id, question, pass}` | yes | `pass` is `"yes"` or `"no"`. |
| `needs` | list of `{id, label, signals, anti}` | yes | Problems solved, signs that light them, signs that park them. |
| `exclusions` | `{salt_name, domain_hashes}` | yes | Salted domain hashes only; never names or plain domains. |
| `limits` | `{queries, candidates_per_query, candidates, pursue, people_per_firm}` | yes | Work caps. |
| `demo_mode` | `"yes"` / `"no"` | yes | `"yes"` = made-up sample people only. |
| `created_at` | ISO datetime | yes | e.g. `2026-12-18T13:32:46+05:30`. |

Tab Brief columns, in order:
`brief_id,product,product_summary,kinds,size_min,size_max,regions,held_industries,decision_maker_titles,user_titles,signals,gates,needs,exclusions,limits,demo_mode,created_at`

Check a brief by starting it with the Conductor; a malformed brief shows up as a failed `plan` step with its problems in tab Steps.
