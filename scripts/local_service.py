"""Local-only process management shared by the four shell entry points."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener
import uuid


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = Path(__file__).resolve()
PORTS = {"frontend": 8501, "backend": 8000}


@contextmanager
def service_lock(service):
    runtime = ROOT / ".run"
    runtime.mkdir(mode=0o700, exist_ok=True)
    with (runtime / f"{service}.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield runtime / f"{service}.pid"


def read_state(path):
    if not path.exists():
        return None
    try:
        state = json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        raise RuntimeError(f"Cannot read PID file {path}: {exc}") from exc
    if (
        not isinstance(state, dict)
        or type(state.get("pid")) is not int
        or state["pid"] <= 1
        or not isinstance(state.get("token"), str)
        or len(state["token"]) != 32
        or any(c not in "0123456789abcdef" for c in state["token"])
    ):
        raise RuntimeError(f"Invalid PID file {path}; refusing to signal any process.")
    return state


def matches_process(service, state):
    result = subprocess.run(
        ["ps", "-p", str(state["pid"]), "-o", "command="],
        capture_output=True, text=True, check=False,
    )
    marker = f"{SCRIPT} _serve {service} {state['token']} "
    return result.returncode == 0 and marker in result.stdout


def local_environment():
    env = os.environ.copy()
    env.setdefault("DEPLOYMENT_MODE", "local")
    if env["DEPLOYMENT_MODE"].lower() != "local":
        raise RuntimeError("These scripts require DEPLOYMENT_MODE=local.")
    env.setdefault("LOCAL_DEALS_PATH", str(ROOT / "deals.json"))
    env.setdefault("LOCAL_CREDENTIAL_PATH", str(Path.home() / ".config/rental-platform/credential"))
    for key in ("LOCAL_DEALS_PATH", "LOCAL_CREDENTIAL_PATH"):
        path = Path(env[key]).expanduser()
        if not path.is_absolute():
            raise RuntimeError(f"{key} must be an absolute path.")
        env[key] = str(path.resolve())
    credential = Path(env["LOCAL_CREDENTIAL_PATH"])
    try:
        if not credential.is_file() or credential.stat().st_mode & 0o077:
            raise RuntimeError("Local credential missing or unsafe; create it using README instructions.")
        if not credential.read_text(encoding="utf-8").strip():
            raise RuntimeError("Local credential file is empty.")
    except (OSError, UnicodeError) as exc:
        raise RuntimeError(f"Cannot read local credential file: {exc}") from exc
    return env


def start(service, port=None):
    port = PORTS[service] if port is None else port
    with service_lock(service) as pid_file:
        state = read_state(pid_file)
        if state and matches_process(service, state):
            print(f"{service} already running (PID {state['pid']}).")
            return
        if state:
            print(f"Removing stale {service} PID file; its process no longer matches.")
            pid_file.unlink()
        base = ROOT / "backend" if service == "backend" else ROOT
        python = base / ".venv/bin/python"
        if not python.is_file() or not os.access(python, os.X_OK):
            raise RuntimeError(f"Missing virtualenv interpreter: {python}. Follow README setup.")
        env = local_environment()
        try:
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", port))
        except OSError as exc:
            raise RuntimeError(f"{service} port {port} is unavailable; no process was started.") from exc
        token = uuid.uuid4().hex
        log_file = pid_file.with_suffix(".log")
        with log_file.open("a") as log:
            process = subprocess.Popen(
                [sys.executable, str(SCRIPT), "_serve", service, token, str(port)],
                cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
            )
        try:
            pid_file.write_text(json.dumps({"pid": process.pid, "token": token}))
            endpoint = "/health" if service == "backend" else "/_stcore/health"
            url = f"http://127.0.0.1:{port}"
            opener = build_opener(ProxyHandler({}))
            deadline = time.monotonic() + 30
            while process.poll() is None and time.monotonic() < deadline:
                try:
                    with opener.open(url + endpoint, timeout=0.5) as response:
                        if response.status == 200 and process.poll() is None:
                            print(f"{service} ready: {url} (PID {process.pid})\nLog: {log_file}")
                            return
                except (URLError, OSError, TimeoutError):
                    pass
                time.sleep(0.1)
            raise RuntimeError(f"{service} failed to become ready. See {log_file}")
        except (OSError, RuntimeError, KeyboardInterrupt):
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired as exc:
                    raise RuntimeError(f"{service} did not stop; retained {pid_file}. See {log_file}") from exc
            pid_file.unlink(missing_ok=True)
            raise


def stop(service):
    with service_lock(service) as pid_file:
        state = read_state(pid_file)
        if not state:
            print(f"{service} is not running.")
            return
        if not matches_process(service, state):
            print(f"Removing stale {service} PID file; no matching process was signalled.")
            pid_file.unlink()
            return
        try:
            os.kill(state["pid"], signal.SIGTERM)
        except ProcessLookupError:
            pass
        deadline = time.monotonic() + 10
        while matches_process(service, state):
            if time.monotonic() >= deadline:
                raise RuntimeError(f"{service} did not stop; retained {pid_file}. Check its log.")
            time.sleep(0.1)
        pid_file.unlink()
        print(f"{service} stopped.")


def serve(service, port):
    base = ROOT / "backend" if service == "backend" else ROOT
    python = str(base / ".venv/bin/python")
    if service == "backend":
        command = [
            python, "-m", "uvicorn", "app.main:create_app", "--factory",
            "--host", "127.0.0.1", "--port", str(port),
        ]
    else:
        command = [
            python, "-m", "streamlit", "run", str(ROOT / "app.py"),
            "--server.address", "127.0.0.1", "--server.port", str(port),
            "--server.headless", "true", "--browser.gatherUsageStats", "false",
        ]
    child = None
    stopping = False

    def terminate(_signal, _frame):
        nonlocal stopping
        stopping = True
        if child is not None and child.poll() is None:
            child.terminate()

    signal.signal(signal.SIGTERM, terminate)
    signal.signal(signal.SIGINT, terminate)
    child = subprocess.Popen(command, cwd=base)
    if stopping and child.poll() is None:
        child.terminate()
    return child.wait()


def main():
    if len(sys.argv) == 5 and sys.argv[1] == "_serve":
        return serve(sys.argv[2], int(sys.argv[4]))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "stop"))
    parser.add_argument("service", choices=tuple(PORTS))
    args = parser.parse_args()
    try:
        if args.action == "start":
            start(args.service)
        else:
            stop(args.service)
    except (OSError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
