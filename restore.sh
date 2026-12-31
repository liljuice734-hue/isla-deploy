#!/usr/bin/env bash
# Puts the data back as it was in a backup: ./restore.sh backups/stock-20261231-020000.dump
# shellcheck source=common.sh
. "$(dirname "$0")/common.sh"
FILE=${1:-}
[ -f "$FILE" ] || { echo "Use: ./restore.sh backups/<file>. The backups are:"; ls -1 backups 2> /dev/null; exit 2; }
ready
RELEASE=$(cat .release 2> /dev/null) || fail "Nothing is deployed here yet. Run ./deploy.sh first."
export RELEASE
running db || fail "The database is not running. Run ./deploy.sh first."

echo "This replaces ALL current data with $FILE. A backup of the current data is made first."
if [ "${2:-}" != "--yes" ]; then read -r -p "Type restore to go on: " word; [ "${word%$'\r'}" = restore ] || fail "Nothing was changed."; fi

say "Checking the backup, and saving the current data"
docker compose exec -T db pg_restore --list < "$FILE" > /dev/null || fail "This backup cannot be read. Nothing was changed."
docker compose run --rm --no-deps -T backup now || fail "The current data could not be saved. Nothing was changed."

say "Restoring"
docker compose stop api
# All or nothing: a problem in the middle leaves the current data as it was.
DONE=yes
docker compose exec -T db pg_restore --username stock --dbname stock --clean --if-exists --no-owner --single-transaction --exit-on-error < "$FILE" || DONE=no
docker compose up --detach --wait --wait-timeout 180 api
[ $DONE = yes ] || fail "The restore did not work. The data is as it was before."
answers || fail "The data was restored, but the app does not answer. Run: RELEASE=$RELEASE docker compose logs api"
say "Restored from $FILE"
