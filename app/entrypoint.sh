#!/bin/sh
# Reads the database password from its file, so that it is not shown by "docker inspect".
set -eu
DATABASE_URL="postgresql://stock:$(cat /run/secrets/db_password)@db/stock"
export DATABASE_URL
exec "$@"
