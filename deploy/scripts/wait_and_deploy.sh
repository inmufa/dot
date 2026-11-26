#!/usr/bin/env bash
# Wait for a Dot session to go idle, then rebuild/redeploy. Loads DOT_API_TOKEN
# from .env without printing it. Usage: wait_and_deploy.sh <session_id> [services...]
set -euo pipefail

root="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$root"

sid="${1:?usage: wait_and_deploy.sh <session_id> [services...]}"
shift || true
services=("$@")
[ ${#services[@]} -eq 0 ] && services=(dot-backend dot-web)

token="$(sed -n 's/^DOT_API_TOKEN=//p' .env | tail -n1)"
[ -n "$token" ] || { echo "DOT_API_TOKEN not found in .env" >&2; exit 1; }

echo "watching session $sid, will deploy [${services[*]}] once it goes idle..."
while :; do
  state="$(curl -s -H "Authorization: Bearer $token" "http://127.0.0.1:8000/v1/sessions/$sid" | sed -n 's/.*"state":"\([a-z_]*\)".*/\1/p')"
  [ "$state" = "idle" ] && break
  [ -z "$state" ] && { echo "session lookup failed, retrying..." >&2; }
  sleep 5
done

echo "session idle, deploying..."
bash deploy/scripts/compose.sh up -d --build "${services[@]}"
