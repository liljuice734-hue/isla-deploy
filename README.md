# Isla Deploy

Puts an app and its database online with one command. Built by IslaTech.

It runs the [Stock & Orders API](https://github.com/liljuice734-hue/isla-stock-api) with PostgreSQL, HTTPS and daily backups, in Docker.

**Demo project.** It has not been used for a real business yet.

```bash
./deploy.sh
```

## What the command does

1. Makes the passwords on the first run. They are never printed
2. Saves a backup before an update. No backup, no update
3. Builds and starts the new version, then checks that the app and database answer
4. Goes back to the version before if the new one does not work
5. Checks the public address

Only the web proxy can be reached from outside. The database is on a closed network, and the app does not run as root.

## Try it

Needs a Linux server, or a computer with Docker Desktop, and Git. On Windows use Git Bash.

```bash
git clone https://github.com/liljuice734-hue/isla-stock-api.git
git clone https://github.com/liljuice734-hue/isla-deploy.git
cd isla-deploy
./deploy.sh
```

If port 80 or 443 is taken, it says so. Choose other numbers in `.env`.

Open http://localhost/docs. The admin password is in `secrets/admin_password`.

## Use it on a server

1. Point a domain, such as `stock.example.com`, to the server, and open ports 80 and 443
2. Copy `.env.example` to `.env` and set `SITE_ADDRESS=stock.example.com` and `ADMIN_EMAIL`
3. Run `./deploy.sh`. HTTPS is set up by itself

| To do this | Run |
| --- | --- |
| Update | Get the new code in `isla-stock-api`, then `./deploy.sh` |
| Put a backup back | `./restore.sh backups/<file>` |
| Stop, and keep the data | `./stop.sh` |

**Copy `backups/` and `secrets/` to another place, and keep them private.** If the server is lost, so are the copies on it.

## Test it

```bash
pip install -r requirements-dev.txt
python -m pytest
```

These test the scripts' decisions with a stand-in for Docker. `tests/real.sh` runs everything with real Docker on GitHub: deploy, update, break a version on purpose, back up and restore.

## Known limits

- HTTPS with a real domain has not been tested yet
- One server. The app is away for a few seconds during an update
- Going back brings back the program, not the data. Use `restore.sh` for data
- Backups stay on the same server unless you copy them
- Nobody is told when something stops. Use an outside check on `/health`
- Moving to a new main version of PostgreSQL is not automatic

Copyright IslaTech. All rights reserved.
