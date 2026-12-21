#!/usr/bin/env bash
# Plug-and-play bootstrap for the GTM Account Engine.
set -euo pipefail
cd "$(dirname "$0")"

echo "== GTM Account Engine setup =="

# 1. Python 3.9+
if ! command -v python3 >/dev/null 2>&1; then
  echo "ERROR: python3 not found. Install Python 3.9 or newer." >&2
  exit 1
fi
python3 - <<'PY'
import sys
if sys.version_info < (3, 9):
    sys.exit("ERROR: Python 3.9+ is required (found %s)" % sys.version.split()[0])
print("Python", sys.version.split()[0], "OK")
PY

# 2. Virtual environment (the engine needs no third-party packages, but this keeps things tidy)
if [ ! -d .venv ]; then
  if python3 -m venv .venv >/dev/null 2>&1; then
    echo "Created .venv"
  else
    echo "Note: could not create .venv (python3-venv missing?). Continuing with system python3."
  fi
fi
if [ -x .venv/bin/python ]; then PY="$PWD/.venv/bin/python"; else PY="$(command -v python3)"; fi
if [ -s requirements.txt ] && grep -qvE '^\s*(#|$)' requirements.txt; then
  "$PY" -m pip install -q -r requirements.txt
fi

# 3. Environment file
if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env from .env.example (fill in your own values; keep it private)"
else
  echo ".env already exists, leaving it alone"
fi

# 4. Working folders and example map
mkdir -p engine/tmp engine/out tmp
if [ ! -f engine/supabase_map.json ]; then
  cp engine/supabase_map.example.json engine/supabase_map.json
  echo "Created engine/supabase_map.json from the example (fill in table names only if you use a database)"
fi

# 5. Self-test
echo "== Running engine self-test =="
( cd engine && "$PY" engine_checks.py selftest )

cat <<'EOF'

Next steps (see SETUP.md):
  1. Create the Google Sheet from engine/record/*.csv (one tab per file, headers only).
  2. Create the 13 bots from agents/01-conductor.md ... agents/13-learner.md (agents/roster.json lists them),
     paste in your sheet link, and teach the skills in skills/<name>/SKILL.md.
  3. Create each bot's routine with the name and schedule in agents/roster.json, starting paused.
  4. Start in demo mode: copy briefs/example-brief.json to engine/briefs/ and tell the Conductor "new brief <brief_id>".
  5. Only switch to live mode after reading SETUP.md, "Switching from demo mode to live mode".
EOF
