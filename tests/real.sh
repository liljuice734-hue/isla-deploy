#!/usr/bin/env bash
# The whole thing with real Docker. It needs a machine that can be thrown away, such as GitHub's.
set -euo pipefail
cd "$(dirname "$0")/.."
[ "${CI:-}" = true ] || { echo "This is for CI only: it makes and changes data."; exit 2; }
URL=http://localhost:8088
step() { printf '\n######## %s\n' "$*"; }
get() { curl --fail --silent --show-error -H "Authorization: Bearer $TOKEN" "$URL$1"; }
post() { curl --fail --silent --show-error -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d "$2" "$URL$1"; }
stock() { get /v1/products/TEST-1 | python3 -c 'import json, sys; print(json.load(sys.stdin)["stock"])'; }
sign_in() { TOKEN=$(python3 -c 'import json; print(json.dumps({"email": "admin@stock.example", "password": open("secrets/admin_password").read().strip()}))' | curl --fail --silent --show-error -H 'Content-Type: application/json' -d @- $URL/v1/sign-in | python3 -c 'import json, sys; print(json.load(sys.stdin)["token"])'); }
same() { [ "$1" = "$2" ] || { echo "Expected $2, got $1"; exit 1; }; echo "ok: $3"; }

step "First deployment"
# Some of GitHub's computers use port 443 for themselves.
sed -e 's/^HTTP_PORT=.*/HTTP_PORT=8088/' -e 's/^HTTPS_PORT=.*/HTTPS_PORT=8443/' .env.example > .env
./deploy.sh
curl --fail --silent $URL/health | grep postgresql
sign_in
post /v1/products '{"sku": "TEST-1", "name": "Test product", "price": "10"}' > /dev/null
post /v1/products/TEST-1/movements '{"change": 7, "kind": "delivery"}' > /dev/null
same "$(stock)" 7 "the app saves to the database"

step "The database is closed to the outside, and the app is not root"
same "$(docker ps --format '{{.Names}} {{.Ports}}' | grep -E 'db|api' | grep -c -- '->' || true)" 0 "only the proxy has open ports"
RELEASE=$(cat .release); export RELEASE
same "$(docker compose exec -T api id -u)" 10001 "the app runs as its own user"
unset RELEASE

step "An update keeps the data"
first=$(cat .release); sleep 1; ./deploy.sh
[ "$(cat .release)" != "$first" ]
same "$(stock)" 7 "the data is still there"

step "A broken version is taken back"
good=$(cat .release); cp ../isla-stock-api/run_server.py /tmp/run_server.py
echo 'raise SystemExit("broken on purpose")' > ../isla-stock-api/run_server.py
if ./deploy.sh; then echo "A broken version was accepted"; exit 1; fi
cp /tmp/run_server.py ../isla-stock-api/run_server.py
same "$(cat .release)" "$good" "the version before is running"
same "$(stock)" 7 "and still works"

step "Backup and restore"
RELEASE=$good docker compose run --rm --no-deps -T backup now | tee /tmp/name
file=backups/$(tr -d '\r' < /tmp/name | grep -o 'stock-.*dump')
post /v1/products/TEST-1/movements '{"change": -5, "kind": "correction"}' > /dev/null
same "$(stock)" 2 "the stock changed after the backup"
sleep 1; ./restore.sh "$file" --yes
sign_in
same "$(stock)" 7 "the restore brought it back"

./stop.sh
echo; echo "ALL CHECKS PASSED"
