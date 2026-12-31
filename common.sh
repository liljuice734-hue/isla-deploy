# shellcheck shell=bash
# Shared by deploy.sh, restore.sh and stop.sh
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
say() { printf '\n== %s\n' "$*"; }
fail() { printf '\nSTOPPED: %s\n' "$*" >&2; exit 1; }
ready() {
  docker info > /dev/null 2>&1 || fail "Docker is not running, or this user may not use it."
  docker compose version > /dev/null 2>&1 || fail "Docker Compose is missing. It comes with Docker Desktop and Docker Engine."
}
setting() { sed -n "s/^$1=//p" .env | tail -n 1 | tr -d '\r'; }
answers() { docker compose exec -T proxy wget -q -T 5 -O /dev/null http://api:8000/health; }
in_use() { command -v ss > /dev/null && [ -n "$(ss -Hltn "sport = :$1" 2> /dev/null)" ]; }
running() { [ -n "$(docker compose ps --quiet --status running "$1" 2> /dev/null)" ]; }
