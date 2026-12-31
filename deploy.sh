#!/usr/bin/env bash
# Puts the app and its database online, or updates them: ./deploy.sh
# shellcheck source=common.sh
. "$(dirname "$0")/common.sh"
ready

if [ ! -f .env ]; then cp .env.example .env; say "Made .env with settings for trying it on this computer"; fi
APP=$(setting APP_DIR); APP=${APP:-../isla-stock-api}
[ -f "$APP/run_server.py" ] || fail "The app is not in $APP. Set APP_DIR in .env."

# Passwords are made once and never printed. Losing db_password locks you out of the database.
mkdir -p secrets backups; chmod 700 secrets backups
make_secret() { [ -s "secrets/$1" ] || { openssl rand -hex 24 > "secrets/$1.part"; chmod "$2" "secrets/$1.part"; mv "secrets/$1.part" "secrets/$1"; }; }
make_secret db_password 644 # the app reads it as another user; the folder is closed to others
make_secret admin_password 600

BEFORE=$(cat .release 2> /dev/null || true)
RELEASE=${BEFORE:-first}; export RELEASE
if running db; then
  say "Saving a backup first"
  docker compose run --rm --no-deps -T backup now || fail "No backup could be made, so nothing was changed."
fi

if ! running proxy; then
  HTTP=$(setting HTTP_PORT); HTTPS=$(setting HTTPS_PORT)
  for port in "${HTTP:-80}" "${HTTPS:-443}"; do
    if in_use "$port"; then fail "Port $port is used by another program, often another web server. To see it: sudo ss -ltnp 'sport = :$port'. To only try this, choose another number in .env. Nothing was changed."; fi
  done
fi

RELEASE=$(date -u +%Y%m%d-%H%M%S)
say "Building version $RELEASE"
docker compose build api || fail "The new version could not be built. What was running still is."

say "Starting"
if docker compose up --detach --wait --wait-timeout 180 db api proxy && answers; then
  echo "$RELEASE" > .release
else
  docker compose logs --tail 30 api || true
  [ -n "$BEFORE" ] || fail "The first version did not start. The messages above say why."
  say "The new version does not work. Going back to $BEFORE"
  RELEASE=$BEFORE
  if docker compose up --detach --wait --wait-timeout 180 db api proxy && answers; then
    fail "Version $BEFORE is running again. The new one was not kept."
  fi
  fail "Going back did not work either. Run: RELEASE=$BEFORE docker compose logs"
fi
docker compose up --detach backup

if [ ! -f secrets/.admin-made ]; then
  say "Making the first admin"
  # shellcheck disable=SC2016 # expanded inside the container
  docker compose exec -T api sh -c 'read -r ADMIN_PASSWORD; export ADMIN_PASSWORD; exec /entrypoint.sh python add_admin.py "$1"' sh "$(setting ADMIN_EMAIL)" < secrets/admin_password \
    || fail "The app is running, but the admin was not made. Run ./deploy.sh again."
  touch secrets/.admin-made
fi

# Keep this version and the two before it.
docker image ls isla-stock-api --format '{{.Tag}}' | sort -r | tail -n +4 | while read -r old; do
  docker image rm "isla-stock-api:$old" > /dev/null 2>&1 || true
done

ADDRESS=$(setting SITE_ADDRESS); case $ADDRESS in http*) ;; *) ADDRESS="https://$ADDRESS" ;; esac
HTTP=$(setting HTTP_PORT); case $ADDRESS in http://localhost) [ "${HTTP:-80}" = 80 ] || ADDRESS="$ADDRESS:$HTTP" ;; esac
if curl --fail --silent --output /dev/null --retry 12 --retry-delay 5 --retry-all-errors --max-time 10 "$ADDRESS/health"; then
  say "Version $RELEASE is running at $ADDRESS"
  echo "Sign in as $(setting ADMIN_EMAIL). The password is in secrets/admin_password."
else
  fail "Version $RELEASE is running, but $ADDRESS does not answer. Check that the domain points here and ports 80 and 443 are open."
fi
