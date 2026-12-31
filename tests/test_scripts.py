"""Tests the scripts' decisions with a stand-in for Docker. tests/real.sh uses real Docker."""

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

import pytest
import yaml

HERE = Path(__file__).parent.parent
BASH = os.environ.get("BASH_PATH") or (r"C:\Program Files\Git\bin\bash.exe" if sys.platform == "win32" else "bash")
FILES = ("deploy.sh", "restore.sh", "stop.sh", "common.sh", "backup.sh", "compose.yaml", ".env.example")

# Writes down every call. Files named fail-<word> make calls with that word fail.
DOCKER = r"""#!/usr/bin/env bash
printf '%s | %s\n' "${RELEASE:-none}" "$*" >> "$FAKE/calls"
case "$*" in *add_admin*) cat > "$FAKE/admin-stdin" ;; *"exec -T db pg_restore"*) cat > /dev/null ;; esac
for f in "$FAKE"/fail-*; do
  [ -e "$f" ] || continue
  word=${f##*/fail-}; only=$(cat "$f")
  case "$*" in *"$word"*) [ -z "$only" ] || [ "$only" != "${RELEASE:-none}" ] && { echo "fake: $word failed" >&2; exit 1; } ;; esac
done
case "$*" in *"ps --quiet"*) [ -e "$FAKE/up" ] && echo abc ;; *"--wait"*) touch "$FAKE/up" ;; "image ls"*) printf '20260101-000001\n20260101-000004\n20260101-000003\n20260101-000002\n20260101-000005\n' ;; esac
exit 0
"""


@pytest.fixture
def server(tmp_path):
    class Server:
        folder, fake = tmp_path / "isla-deploy", tmp_path / "fake"

        def run(self, *command, typed=""):
            # BASH_ENV runs before each script. Git Bash would otherwise put its own programs first.
            env = os.environ | {"FAKE": self.fake.as_posix(), "BASH_ENV": (self.fake / "first").as_posix()}
            env.pop("RELEASE", None)
            result = subprocess.run([BASH, *command], cwd=self.folder, env=env, input=typed, capture_output=True, text=True, timeout=60)
            result.all = result.stdout + result.stderr
            return result

        def calls(self):
            file = self.fake / "calls"
            found = file.read_text().splitlines() if file.exists() else []
            file.unlink(missing_ok=True)
            return found

        def fail(self, word, unless=""):
            (self.fake / f"fail-{word}").write_text(unless, newline="\n")

        def read(self, name):
            return (self.folder / name).read_text().strip()

    s = Server()
    s.folder.mkdir()
    s.fake.mkdir()
    for name in FILES:
        shutil.copy(HERE / name, s.folder / name)
    for name, text in (("docker", DOCKER), ("curl", "#!/usr/bin/env bash\n[ ! -e \"$FAKE/closed\" ]\n"),
                       ("ss", "#!/usr/bin/env bash\ncase \"$*\" in *:443) [ ! -e \"$FAKE/busy\" ] || echo LISTEN ;; esac\n")):
        (s.fake / name).write_text(text, newline="\n")
        (s.fake / name).chmod(0o755)
    (s.fake / "first").write_text('PATH="$(cd "$FAKE" && pwd):$PATH"\n', newline="\n")
    (tmp_path / "isla-stock-api").mkdir()
    (tmp_path / "isla-stock-api" / "run_server.py").touch()
    return s


def at(calls, words):
    return next(i for i, call in enumerate(calls) if words in call)


def test_first_deployment(server):
    done = server.run("deploy.sh")
    assert done.returncode == 0, done.all
    calls = server.calls()
    assert at(calls, "build api") < at(calls, "--wait") < at(calls, "add_admin")
    assert not any("backup now" in c for c in calls)  # there is nothing to save yet
    password = server.read("secrets/admin_password")
    assert len(password) == 48 and (server.fake / "admin-stdin").read_text().strip() == password
    assert password not in done.all + "".join(calls) and server.read("secrets/db_password") not in done.all + "".join(calls)
    assert server.read(".release") in done.stdout


def test_an_update_saves_first_and_keeps_the_passwords(server):
    server.run("deploy.sh")
    before, release = server.read("secrets/db_password"), server.read(".release")
    server.calls()
    time.sleep(1.1)
    assert server.run("deploy.sh").returncode == 0
    calls = server.calls()
    assert at(calls, "backup now") < at(calls, "build api") and not any("add_admin" in c for c in calls)
    assert server.read("secrets/db_password") == before and server.read(".release") > release
    assert [c.split(":")[-1] for c in calls if "image rm" in c] == ["20260101-000002", "20260101-000001"]


@pytest.mark.parametrize("word", ["--wait", "wget"])
def test_a_bad_version_is_taken_back(server, word):
    server.run("deploy.sh")
    good = server.read(".release")
    server.calls()
    time.sleep(1.1)
    server.fail(word, unless=good)
    done = server.run("deploy.sh")
    assert done.returncode == 1 and f"Version {good} is running again" in done.all
    assert server.read(".release") == good
    assert [c for c in server.calls() if "--wait" in c][-1].startswith(good)


def test_nothing_changes_without_a_backup(server):
    server.run("deploy.sh")
    server.calls()
    server.fail("backup now")
    done = server.run("deploy.sh")
    assert done.returncode == 1 and "nothing was changed" in done.all
    assert not any("build" in c or "--wait" in c for c in server.calls())


def test_a_failed_build_leaves_the_old_version(server):
    server.run("deploy.sh")
    good = server.read(".release")
    server.calls()
    server.fail("build api")
    assert server.run("deploy.sh").returncode == 1
    assert server.read(".release") == good and not any("--wait" in c for c in server.calls())


def test_a_first_version_that_fails(server):
    server.fail("--wait")
    done = server.run("deploy.sh")
    assert done.returncode == 1 and "first version did not start" in done.all and not (server.folder / ".release").exists()


def test_the_admin_is_tried_again(server):
    server.fail("add_admin")
    assert "admin was not made" in server.run("deploy.sh").all
    (server.fake / "fail-add_admin").unlink()
    server.calls()
    assert server.run("deploy.sh").returncode == 0 and any("add_admin" in c for c in server.calls())


def test_problems_are_explained(server):
    server.fail("info")
    assert "Docker is not running" in server.run("deploy.sh").all
    (server.fake / "fail-info").unlink()
    (server.fake / "closed").touch()
    done = server.run("deploy.sh")
    assert done.returncode == 1 and "does not answer" in done.all
    (server.folder / ".env").write_text("APP_DIR=../nothing\n")
    assert "Set APP_DIR" in server.run("deploy.sh").all


def test_a_busy_port_is_explained_before_building(server):
    (server.fake / "busy").touch()
    done = server.run("deploy.sh")
    assert done.returncode == 1 and "Port 443 is used by another program" in done.all
    assert not any("build" in c for c in server.calls())
    settings = (server.folder / ".env.example").read_text().replace("HTTP_PORT=80", "HTTP_PORT=8088").replace("HTTPS_PORT=443", "HTTPS_PORT=8443")
    (server.folder / ".env").write_text(settings, newline="\n")
    done = server.run("deploy.sh")
    assert done.returncode == 0 and "running at http://localhost:8088" in done.stdout


def test_restore_asks_and_saves_first(server):
    server.run("deploy.sh")
    (server.folder / "backups/stock-1.dump").write_text("data")
    server.calls()
    assert server.run("restore.sh").returncode == 2
    assert "Nothing was changed" in server.run("restore.sh", "backups/stock-1.dump", typed="no\n").all
    assert not any("pg_restore" in c or "stop" in c for c in server.calls())
    done = server.run("restore.sh", "backups/stock-1.dump", typed="restore\n")
    assert done.returncode == 0, done.all
    calls = server.calls()
    assert at(calls, "pg_restore --list") < at(calls, "backup now") < at(calls, "stop api") < at(calls, "--single-transaction") < at(calls, "--wait")


def test_a_failed_restore_starts_the_app_again(server):
    server.run("deploy.sh")
    (server.folder / "backups/stock-1.dump").write_text("data")
    server.calls()
    server.fail("--single-transaction")
    done = server.run("restore.sh", "backups/stock-1.dump", "--yes")
    assert done.returncode == 1 and "as it was before" in done.all and any("--wait" in c for c in server.calls())


def test_stop_keeps_the_data(server):
    server.run("deploy.sh")
    server.calls()
    assert server.run("stop.sh").returncode == 0
    down = server.calls()[-1]
    assert down.endswith("compose down") and "-v" not in down


def test_what_is_open_and_what_is_not():
    services = yaml.safe_load((HERE / "compose.yaml").read_text())
    s = services["services"]
    assert [name for name, x in s.items() if "ports" in x] == ["proxy"]
    assert services["networks"]["inside"]["internal"] is True and s["db"]["networks"] == ["inside"] and s["proxy"]["networks"] == ["front"]
    assert "PASSWORD:" not in (HERE / "compose.yaml").read_text().replace("PASSWORD_FILE:", "")
    assert s["backup"]["entrypoint"][-1] == "/backup.sh" and s["backup"]["command"] == ["daily"]  # so "run backup now" makes one
    ignored = (HERE / ".gitignore").read_text().split()
    assert {".env", "secrets/", "backups/"} <= set(ignored)


PG = os.environ.get("TEST_PG_BIN")


@pytest.mark.skipif(not PG or not os.environ.get("TEST_DATABASE_URL"), reason="needs TEST_PG_BIN and an empty TEST_DATABASE_URL")
def test_real_backup_and_restore(tmp_path):
    """The real backup script and the real restore options with a real PostgreSQL."""
    url = os.environ["TEST_DATABASE_URL"]
    server = urlsplit(url)
    env = os.environ | {"PATH": f"{PG}{os.pathsep}{os.environ['PATH']}", "BACKUP_FOLDER": tmp_path.as_posix(), "PGDATABASE": server.path[1:],
                        "PGHOST": server.hostname, "PGPORT": str(server.port or 5432), "PGUSER": server.username, "PGPASSWORD": server.password or "", "PGCONNECT_TIMEOUT": "10"}

    def psql(sql):
        return subprocess.run([str(Path(PG) / "psql"), "-d", url, "-At", "-v", "ON_ERROR_STOP=1", "-c", sql], capture_output=True, text=True, check=True).stdout.strip()

    def restore(file):
        with file.open("rb") as data:
            return subprocess.run([str(Path(PG) / "pg_restore"), "--dbname", url, "--clean", "--if-exists", "--no-owner", "--single-transaction", "--exit-on-error"], stdin=data, capture_output=True).returncode

    psql("DROP TABLE IF EXISTS lines, goods; CREATE TABLE goods (id serial PRIMARY KEY, n int); CREATE TABLE lines (g int REFERENCES goods); INSERT INTO goods (n) SELECT * FROM generate_series(1, 500); INSERT INTO lines VALUES (7)")
    made = subprocess.run([BASH, str(HERE / "backup.sh"), "now"], env=env, capture_output=True, text=True, timeout=30)
    assert made.returncode == 0, made.stderr
    file = tmp_path / made.stdout.strip()
    psql("DELETE FROM lines; DELETE FROM goods; INSERT INTO goods (n) VALUES (-1)")
    broken = tmp_path / "broken.dump"
    broken.write_bytes(file.read_bytes()[:-400])
    assert restore(broken) != 0 and psql("SELECT count(*), min(n) FROM goods") == "1|-1"  # left as it was
    assert restore(file) == 0 and psql("SELECT count(*), sum(n) FROM goods") == "500|125250" and psql("SELECT g FROM lines") == "7"

    old = tmp_path / "stock-20200101-000000.dump"
    old.write_text("old")
    os.utime(old, (0, 0))
    bad = subprocess.run([BASH, str(HERE / "backup.sh"), "now"], env=env | {"PGDATABASE": "not_here"}, capture_output=True, text=True)
    assert bad.returncode == 1 and old.exists() and not list(tmp_path.glob("*.part")) and not list(tmp_path.glob(".*.part"))
    time.sleep(1.1)
    assert subprocess.run([BASH, str(HERE / "backup.sh"), "now"], env=env, capture_output=True).returncode == 0
    assert not old.exists() and file.exists()
    psql("DROP TABLE lines, goods")
