"""Set up (first time) and start the API, worker and dashboard.  Usage:  python scripts/start.py"""
import os
import secrets
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND, FRONTEND, ENV = ROOT / "backend", ROOT / "frontend", ROOT / ".env"
PY = BACKEND / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def stop(message):
    sys.exit(f"\nSTOPPED: {message}")


def setup():
    if sys.version_info < (3, 12):
        stop("Python 3.12 or newer is required")
    if not shutil.which("node"):
        stop("Node.js 22 or newer is required (https://nodejs.org)")
    if not ENV.exists():
        shutil.copy(ROOT / ".env.example", ENV)
        print("Created .env")
    text = ENV.read_text()
    if "\nJWT_SECRET=\n" in text:
        ENV.write_text(text.replace("\nJWT_SECRET=\n", f"\nJWT_SECRET={secrets.token_urlsafe(48)}\n"))
        print("Generated a JWT secret")
    installed = BACKEND / ".venv" / ".installed"
    if not installed.exists():
        print("Installing Python packages (first run only)...")
        if not PY.exists():
            venv.create(BACKEND / ".venv", with_pip=True)
        subprocess.run([PY, "-m", "pip", "install", "-q", "-r", BACKEND / "requirements.txt"], check=True)
        installed.touch()
    if not (FRONTEND / "node_modules").exists():
        print("Installing dashboard packages (first run only)...")
        subprocess.run([shutil.which("npm"), "ci"], cwd=FRONTEND, check=True)


def settings():
    pairs = (line.split("=", 1) for line in ENV.read_text().splitlines() if "=" in line and not line.startswith("#"))
    return {k.strip(): v.strip() for k, v in pairs} | dict(os.environ)


def check_model(env):
    base = env.get("LLM_BASE_URL", "http://localhost:11434/v1").rstrip("/")
    model = env.get("LLM_MODEL", "qwen3.5:4b")
    request = urllib.request.Request(base + "/models")
    if env.get("LLM_API_KEY"):
        request.add_header("Authorization", f"Bearer {env['LLM_API_KEY']}")
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            if f'"{model}"' not in response.read().decode():
                print(f"WARNING: model '{model}' is not listed by {base}. For Ollama run: ollama pull {model}")
            else:
                print(f"Model '{model}' is available")
    except (urllib.error.URLError, TimeoutError, OSError):
        print(f"WARNING: no model server at {base}. The dashboard will open, but workflows will fail until it runs.")


def main():
    setup()
    env = settings()
    print("Preparing the database...")
    if subprocess.run([PY, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, capture_output=True).returncode:
        stop("Cannot set up the database. Is PostgreSQL running, and does DATABASE_URL in .env point to an "
             "existing database? See 'Create the database' in README.md.")
    check_model(env)
    commands = [
        ([PY, "-m", "uvicorn", "--factory", "app.main:create_app", "--port", "8000"], BACKEND),
        ([PY, "-m", "app.worker"], BACKEND),
        ([shutil.which("node"), "node_modules/vite/bin/vite.js", "--port", "5173", "--strictPort"], FRONTEND),
    ]
    running = [subprocess.Popen(c, cwd=d) for c, d in commands]
    print("\nDashboard: http://localhost:5173   API docs: http://localhost:8000/docs   (Ctrl+C stops everything)\n")
    try:
        while all(p.poll() is None for p in running):
            time.sleep(1)
        print("A service stopped unexpectedly; see the messages above.")
    except KeyboardInterrupt:
        pass
    finally:
        for p in running:
            p.terminate()
        for p in running:
            p.wait(timeout=20)


if __name__ == "__main__":
    main()
