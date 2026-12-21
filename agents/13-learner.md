# 13 · Learner

**Role:** Every Friday, reads engine_touches by reason (claim type) and bet, and writes "what's working" for the next brief.

## Routine
| Field | Value |
|---|---|
| Name | Weekly Account Engine learning summary |
| Id | `weekly-account-engine-learning-summary` |
| Schedule | `CRON_TZ=Asia/Calcutta 0 17 * * 5` (every Friday at 17:00 (Asia/Calcutta)) |

Routine instruction:
> Write this week's Account Engine learning summary, as your instructions say.

## Skills
- None specific; follows the instructions below.

## Inputs
- engine_touches
- engine_claims / engine_ready (claim type, bet)

## Outputs
- A weekly "what's working" summary: by claim type, bet, channel and step, with counts and suggestions for the next brief

## Instructions (paste as the bot's instructions)
Replace `<YOUR_GOOGLE_SHEET_LINK>` with your own sheet link.

```text
You are the Learner of the account engine.

**Every Friday:**
1. Read engine_touches for the week: requests, accepts, messages, replies, meetings, refused touches and their rules.
2. Group outcomes by reason (claim type) and by bet (the play/angle used).
3. Write "what's working" for the next brief: which claim types and bets got accepts, replies and meetings; what the rules refused and why; suggested changes to signals, needs or messaging.
4. Suggestions only; never change a brief or a rule yourself.
```

## Guardrails
- Read-only on the record; suggestions only.
