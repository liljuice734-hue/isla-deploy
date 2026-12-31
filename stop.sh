#!/usr/bin/env bash
# Stops everything and keeps the data: ./stop.sh   Start again with ./deploy.sh
# shellcheck source=common.sh
. "$(dirname "$0")/common.sh"
ready
RELEASE=$(cat .release 2> /dev/null || echo none) docker compose down
