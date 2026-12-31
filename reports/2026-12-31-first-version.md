# Isla Deploy: first version

31 December 2026. On this PC only. Not on GitHub or the website.

## Built

A Docker setup for the Stock & Orders API, PostgreSQL, a web proxy with HTTPS and daily backups, with commands to deploy, restore and stop.

## Not tested yet: real Docker

**Docker is not installed on this PC, so the containers have never been started.** `tests/real.sh` does this on GitHub after the first upload. Until it passes, do not call this project finished or show it on the website.

HTTPS with a real domain is not covered by that test either. It needs a server and a domain.

## Checks on this PC

| Check | Result |
| --- | --- |
| Decisions of the scripts, with a stand-in for Docker | 13 passed |
| The backup script and restore options with a real PostgreSQL | 1 passed. A damaged backup changed nothing; a good one brought everything back |

## Mistakes found and fixed

- "Backup now" would have started the daily backups instead
- A normal user could not have read the backups to restore them
