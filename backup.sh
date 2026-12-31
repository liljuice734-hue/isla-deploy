#!/bin/sh
# Runs inside the backup container. "daily" repeats every 24 hours; "now" makes one and prints its name.
set -eu
FOLDER=${BACKUP_FOLDER:-/backups}
umask 077
if [ -f /run/secrets/db_password ]; then PGPASSWORD=$(cat /run/secrets/db_password); export PGPASSWORD; fi

backup() {
  name="stock-$(date -u +%Y%m%d-%H%M%S).dump"
  part="$FOLDER/.$name.part"
  # The copy gets its real name only when it is complete and can be read back.
  if pg_dump --format=custom --no-owner --file="$part" && pg_restore --list "$part" > /dev/null; then
    chown "$(stat -c %u:%g "$FOLDER")" "$part" # so that the person who deploys can read it
    mv "$part" "$FOLDER/$name"
    find "$FOLDER" -name 'stock-*.dump' -mtime +"${BACKUP_DAYS:-14}" -exec rm -f {} +
    echo "$name"
  else
    rm -f "$part"
    echo "The backup failed. Older backups were kept." >&2
    return 1
  fi
}

case ${1:-} in
  now) backup ;;
  daily) while :; do if backup; then sleep 86400; else sleep 600; fi; done ;;
  *) echo "Use: backup.sh now|daily" >&2; exit 2 ;;
esac
