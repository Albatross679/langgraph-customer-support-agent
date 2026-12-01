"""Run promote.sh with stand-in docker, curl and sleep commands. Nothing reaches a real host.

Run with: uvx pytest infra/release
"""

import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).with_name("promote.sh")
PREFIX = "ghcr.io/albatross679/langgraph-customer-support-agent"


def release(letter: str) -> list[str]:
    return [f"{PREFIX}-{app}@sha256:{letter * 64}" for app in ("server", "worker", "frontend")]


OLD, NEW = release("a"), release("b")

DOCKER = """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
with open(os.environ["CALLS"], "a") as calls:
    calls.write(json.dumps(args) + "\\n")
command = args[args.index("compose.yaml") + 1:]
failure = os.environ["FAILURE"]
if command[0] == "pull" and failure == "pull":
    sys.exit(1)
if command[0] == "run" and failure == "migrate":
    sys.exit(1)
if command[0] == "up" and "server" in command:
    images = dict(line.split("=", 1) for line in Path("release.env").read_text().splitlines())
    Path(os.environ["CURRENT"]).write_text(images["SERVER_IMAGE"])
"""

CURL = """#!/usr/bin/env python3
import os, sys
from pathlib import Path
current = Path(os.environ["CURRENT"]).read_text()
failure = os.environ["FAILURE"]
if failure == "rollback-health" or (failure == "health" and current == os.environ["NEW_SERVER"]):
    sys.exit(1)
"""


def command(directory: Path, name: str, text: str) -> None:
    path = directory / name
    path.write_text(text)
    path.chmod(0o755)


def host(tmp_path: Path, *, with_release: bool = True) -> Path:
    app = tmp_path / "app"
    (app / "incoming" / "db" / "migrations").mkdir(parents=True)
    (app / "incoming" / "compose.yaml").write_text("new compose")
    (app / "incoming" / "db" / "migrations" / "2.sql").write_text("new migration")
    (app / ".env").write_text("OPENROUTER_API_KEY=not-read-by-the-script")
    if with_release:
        (app / "compose.yaml").write_text("old compose")
        (app / "db" / "migrations").mkdir(parents=True)
        (app / "db" / "migrations" / "1.sql").write_text("old migration")
        (app / "release.env").write_text(
            "SERVER_IMAGE={}\nWORKER_IMAGE={}\nFRONTEND_IMAGE={}\n".format(*OLD)
        )
    return app


def promote(tmp_path: Path, app: Path, images: list[str], failure: str = "", **env: str):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    command(bin_dir, "docker", DOCKER)
    command(bin_dir, "curl", CURL)
    command(bin_dir, "sleep", "#!/bin/sh\n")
    current = tmp_path / "current"
    if not current.exists():
        current.write_text(OLD[0])
    result = subprocess.run(
        ["bash", str(SCRIPT), *images],
        env={
            **os.environ,
            "PATH": f"{bin_dir}:{os.environ['PATH']}",
            "DEPLOY_APP_DIR": str(app),
            "FAILURE": failure,
            "CURRENT": str(current),
            "CALLS": str(tmp_path / "calls"),
            "NEW_SERVER": NEW[0],
            **env,
        },
        capture_output=True,
        text=True,
    )
    return result, current.read_text()


def test_promote_installs_the_new_release(tmp_path):
    app = host(tmp_path)
    result, running = promote(tmp_path, app, NEW)
    assert result.returncode == 0, result.stderr
    assert running == NEW[0]
    assert (app / "compose.yaml").read_text() == "new compose"
    assert (app / "db" / "migrations" / "2.sql").exists()
    assert (app / "previous" / "release.env").read_text().startswith(f"SERVER_IMAGE={OLD[0]}")


@pytest.mark.parametrize("failure", ["pull", "migrate", "health", "rollback-health"])
def test_promote_when_a_step_fails_restores_the_previous_release(tmp_path, failure):
    app = host(tmp_path)
    result, running = promote(tmp_path, app, NEW, failure)
    assert result.returncode == 1
    assert running == OLD[0]
    assert (app / "compose.yaml").read_text() == "old compose"
    assert not (app / "db" / "migrations" / "2.sql").exists()
    assert (app / "release.env").read_text().startswith(f"SERVER_IMAGE={OLD[0]}")
    assert "restoring the prior immutable release" in result.stderr
    if failure == "rollback-health":
        assert "operator intervention required" in result.stderr


@pytest.mark.parametrize(
    "images",
    [["image:latest", NEW[1], NEW[2]], [NEW[1], NEW[0], NEW[2]], NEW[:2]],
    ids=["tag instead of digest", "images swapped", "missing image"],
)
def test_promote_refuses_bad_images_before_docker(tmp_path, images):
    app = host(tmp_path)
    result, _ = promote(tmp_path, app, images)
    assert result.returncode == 2
    assert not (tmp_path / "calls").exists()


def test_promote_refuses_a_host_without_a_release(tmp_path):
    result, _ = promote(tmp_path, host(tmp_path, with_release=False), NEW)
    assert result.returncode == 2
    assert "PROMOTE_FIRST_RELEASE=1" in result.stderr
    assert not (tmp_path / "calls").exists()


def test_promote_refuses_a_current_release_that_is_not_immutable(tmp_path):
    app = host(tmp_path)
    (app / "release.env").write_text("SERVER_IMAGE=server:latest\n")
    result, _ = promote(tmp_path, app, NEW)
    assert result.returncode == 2
    assert "approved immutable baseline" in result.stderr


def test_first_release(tmp_path):
    app = host(tmp_path, with_release=False)
    result, running = promote(tmp_path, app, NEW, PROMOTE_FIRST_RELEASE="1")
    assert result.returncode == 0, result.stderr
    assert running == NEW[0]
    assert not (app / "previous").exists()


def test_first_release_when_unhealthy_stops_it(tmp_path):
    app = host(tmp_path, with_release=False)
    result, _ = promote(tmp_path, app, NEW, "health", PROMOTE_FIRST_RELEASE="1")
    assert result.returncode == 1
    assert "nothing to roll back to" in result.stderr
    assert '"stop"' in (tmp_path / "calls").read_text()
