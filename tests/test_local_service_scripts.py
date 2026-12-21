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
import argparse, json, os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
parser = argparse.ArgumentParser(add_help=False)
parser.add_argument('--port', '--server.port', type=int)
args, _ = parser.parse_known_args()
Path('observed.json').write_text(json.dumps({
    'cwd': os.getcwd(),
    'source': os.environ['LOCAL_DEALS_PATH'],
    'credential': os.environ['LOCAL_CREDENTIAL_PATH'],
    'mode': os.environ['DEPLOYMENT_MODE'],
}))
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'ok')
HTTPServer(('127.0.0.1', args.port), Handler).serve_forever()
"""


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
        base = root / "backend" if service == "backend" else root
        (base / ".venv/bin").mkdir(parents=True)
        (base / ".venv/bin/python").symlink_to(sys.executable)
        (base / ("uvicorn.py" if service == "backend" else "streamlit.py")).write_text(FAKE_SERVICE)
    credential = root / "private credential"
    credential.write_text("test-only-local-credential")
    credential.chmod(0o600)
    monkeypatch.setenv("LOCAL_CREDENTIAL_PATH", str(credential))
    monkeypatch.delenv("LOCAL_DEALS_PATH", raising=False)
    monkeypatch.delenv("DEPLOYMENT_MODE", raising=False)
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
    base = root / "backend" if service == "backend" else root
    observed = json.loads((base / "observed.json").read_text())
    assert observed == {
        "cwd": str(base),
        "source": str(root / "deals.json"),
        "credential": str(root / "private credential"),
        "mode": "local",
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


def test_missing_credentials_fail_before_launch(launcher, monkeypatch):
    module, root = launcher
    monkeypatch.setenv("LOCAL_CREDENTIAL_PATH", str(root / "missing"))
    with pytest.raises(RuntimeError, match="credential"):
        module.start("frontend", 8501)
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
    (root / "streamlit.py").write_text("raise SystemExit('deliberate startup failure')\n")
    with pytest.raises(RuntimeError, match="frontend.log"):
        module.start("frontend", 8501)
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
