import importlib.util
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
FAKE_SERVICE = """
import argparse, json, os, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
parser = argparse.ArgumentParser(add_help=False)
parser.add_argument('--port', type=int)
parser.add_argument('--host')
args, _ = parser.parse_known_args([a for a in sys.argv[1:] if a != '--'])
Path('observed.json').write_text(json.dumps({
    'cwd': os.getcwd(),
    'host': args.host,
    'mode': os.environ['DEPLOYMENT_MODE'],
    'auth_disabled': os.environ['LOCAL_AUTH_DISABLED'],
}))
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'ok')
HTTPServer(('127.0.0.1', args.port), Handler).serve_forever()
"""


def _write_fake_npm(root, body):
    npm = root / "bin" / "npm"
    npm.parent.mkdir(exist_ok=True)
    npm.write_text(f"#!{sys.executable}\n{body}")
    npm.chmod(0o755)


@pytest.fixture
def launcher(tmp_path, monkeypatch):
    helper = SCRIPTS / "local_service.py"
    assert helper.is_file(), "Shared local service launcher is missing"
    root = tmp_path / "rental app"
    (root / "scripts").mkdir(parents=True)
    shutil.copy(helper, root / "scripts/local_service.py")
    for service in ("frontend", "backend"):
        for action in ("start", "stop"):
            shutil.copy(SCRIPTS / f"{action}_{service}.sh", root / "scripts")
    (root / "backend/.venv/bin").mkdir(parents=True)
    (root / "backend/.venv/bin/python").symlink_to(sys.executable)
    (root / "backend/uvicorn.py").write_text(FAKE_SERVICE)
    # Stand-ins for the Vue app and for `npm run dev`.
    (root / "frontend").mkdir()
    (root / "frontend/package.json").write_text("{}")
    _write_fake_npm(root, FAKE_SERVICE)
    monkeypatch.setenv("PATH", f"{root / 'bin'}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.delenv("DEPLOYMENT_MODE", raising=False)
    monkeypatch.delenv("LOCAL_AUTH_DISABLED", raising=False)
    monkeypatch.setenv("LOCAL_CREDENTIAL_PATH", str(tmp_path / "cfg/local-credential"))
    spec = importlib.util.spec_from_file_location("local_service_launcher", root / "scripts/local_service.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    yield module, root
    for service in ("frontend", "backend"):
        module.stop(service)


@pytest.mark.parametrize("service", ["frontend", "backend"])
def test_start_ready_duplicate_and_stop_from_another_directory(launcher, service, capsys, tmp_path):
    module, root = launcher
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    module.start(service, port)
    state_file = root / ".run" / f"{service}.pid"
    first_state = json.loads(state_file.read_text())
    module.start(service, port)
    assert json.loads(state_file.read_text()) == first_state
    assert "already running" in capsys.readouterr().out
    base = root / service
    observed = json.loads((base / "observed.json").read_text())
    assert observed == {
        "cwd": str(base),
        "host": "127.0.0.1",
        "mode": "local",
        "auth_disabled": "false",
    }
    assert (root / ".run" / f"{service}.log").exists()
    result = subprocess.run(
        ["bash", str(root / "scripts" / f"stop_{service}.sh")],
        cwd=tmp_path, capture_output=True, text=True, timeout=15,
    )
    assert result.returncode == 0, result.stderr
    assert not state_file.exists()
    module.stop(service)


def test_stop_does_not_signal_an_unrelated_pid(launcher):
    module, root = launcher
    runtime = root / ".run"
    runtime.mkdir()
    state = runtime / "frontend.pid"
    state.write_text(json.dumps({"pid": os.getpid(), "token": "0" * 32}))
    module.stop("frontend")
    assert not state.exists()


def test_non_local_mode_fails_before_launch(launcher, monkeypatch):
    module, root = launcher
    monkeypatch.setenv("DEPLOYMENT_MODE", "hosted")
    with pytest.raises(RuntimeError, match="DEPLOYMENT_MODE"):
        module.start("backend", 8000)
    assert not (root / ".run/backend.pid").exists()


def test_explicit_environment_overrides_are_kept(launcher, monkeypatch):
    module, _ = launcher
    monkeypatch.setenv("LOCAL_AUTH_DISABLED", "false")
    assert module.local_environment()["LOCAL_AUTH_DISABLED"] == "false"


def test_missing_frontend_project_fails_clearly_without_starting(launcher):
    module, root = launcher
    (root / "frontend/package.json").unlink()
    with pytest.raises(RuntimeError, match="frontend/package.json"):
        module.start("frontend", 5173)
    assert not (root / ".run/frontend.pid").exists()


def test_missing_virtualenv_fails_without_starting(launcher):
    module, root = launcher
    (root / "backend/.venv/bin/python").unlink()
    with pytest.raises(RuntimeError, match="virtualenv"):
        module.start("backend", 8000)
    assert not (root / ".run/backend.pid").exists()


def test_invalid_pid_file_is_rejected_without_signalling(launcher):
    module, root = launcher
    runtime = root / ".run"
    runtime.mkdir()
    state = runtime / "frontend.pid"
    state.write_text(json.dumps({"pid": 1, "token": "0" * 32}))
    with pytest.raises(RuntimeError, match="refusing to signal"):
        module.stop("frontend")
    state.unlink()


def test_failed_start_reports_log_and_removes_pid(launcher):
    module, root = launcher
    _write_fake_npm(root, "raise SystemExit('deliberate startup failure')\n")
    with socket.socket() as probe:  # a free port, so an owner's server on 5173 cannot change the outcome
        probe.bind(("127.0.0.1", 0))
        free_port = probe.getsockname()[1]
    with pytest.raises(RuntimeError, match="frontend.log"):
        module.start("frontend", free_port)
    assert "deliberate startup failure" in (root / ".run/frontend.log").read_text()
    assert not (root / ".run/frontend.pid").exists()


def test_occupied_port_is_not_adopted_as_our_service(launcher):
    module, root = launcher
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        with pytest.raises(RuntimeError, match="port"):
            module.start("backend", listener.getsockname()[1])
    assert not (root / ".run/backend.pid").exists()


def test_credential_created_0600_not_overwritten_and_passed_to_env(launcher, tmp_path):
    module, _ = launcher
    path = tmp_path / "cfg/local-credential"
    env = module.local_environment()
    assert env["LOCAL_AUTH_DISABLED"] == "false"
    assert env["LOCAL_CREDENTIAL_PATH"] == str(path)
    assert path.stat().st_mode & 0o777 == 0o600
    assert path.parent.stat().st_mode & 0o777 == 0o700
    secret = path.read_text().strip()
    assert len(secret) >= 43  # token_urlsafe(32)
    module.local_environment()
    assert path.read_text().strip() == secret


def test_default_credential_path_honors_xdg_then_home(launcher, monkeypatch, tmp_path):
    module, _ = launcher
    monkeypatch.delenv("LOCAL_CREDENTIAL_PATH")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    assert module.credential_path(dict(os.environ)) == tmp_path / "xdg/rental-application/local-credential"
    monkeypatch.delenv("XDG_CONFIG_HOME")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    assert module.credential_path(dict(os.environ)) == tmp_path / "home/.config/rental-application/local-credential"


def test_no_login_opt_in_creates_no_credential(launcher, monkeypatch, tmp_path):
    module, _ = launcher
    monkeypatch.setenv("LOCAL_AUTH_DISABLED", "true")
    module.local_environment()
    assert not (tmp_path / "cfg").exists()


def test_credential_path_expands_and_resolves(launcher, monkeypatch, tmp_path):
    module, _ = launcher
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    assert module.credential_path({"LOCAL_CREDENTIAL_PATH": "~/c"}) == (tmp_path / "c").resolve()
    assert module.credential_path({"LOCAL_CREDENTIAL_PATH": "rel/c"}) == (tmp_path / "rel/c").resolve()
