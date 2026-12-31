# Isla Deploy: first version

31 December 2026. On GitHub. Not on the website.

## Built

A Docker setup for the Stock & Orders API, PostgreSQL, a web proxy with HTTPS and daily backups, with commands to deploy, restore and stop.

## Real Docker test: passed

Docker is not installed on the owner's PC, so this ran on GitHub's computers with `tests/real.sh`: https://github.com/liljuice734-hue/isla-deploy/actions/runs/53033799902

- The first deployment started, and the app saved to the database
- Only the web proxy had open ports, and the app did not run as root
- An update kept the data
- A version broken on purpose was refused, and the one before came back with its data
- A backup was restored after the data had changed

The first run failed because the test sent a stock number when adding a product, which the API does not allow. The test was corrected; the project itself was not changed.

Repeating the test showed another problem: some of GitHub's computers already use port 443, so the proxy could not start there. A server with another website would have the same problem. `deploy.sh` now checks the ports before it builds and says what is wrong, and the ports can be changed in `.env`.

**Not tested:** HTTPS with a real domain. It needs a server and a domain.

## Checks on this PC

| Check | Result |
| --- | --- |
| Decisions of the scripts, with a stand-in for Docker | 14 passed |
| The backup script and restore options with a real PostgreSQL | 1 passed. A damaged backup changed nothing; a good one brought everything back |

## Mistakes found and fixed

- "Backup now" would have started the daily backups instead
- A normal user could not have read the backups to restore them
