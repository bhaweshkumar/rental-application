"""Print the FastAPI OpenAPI schema as JSON without starting a server.

Run with cwd=backend using backend/.venv/bin/python. Uses a throwaway SQLite
file so the real database is never touched.
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.getcwd())  # cwd=backend; the script dir is not on the path

with tempfile.TemporaryDirectory() as tmp:
    os.environ["DATABASE_URL"] = f"sqlite:///{tmp}/openapi.db"
    os.environ.setdefault("DEPLOYMENT_MODE", "local")
    os.environ.setdefault("LOCAL_AUTH_DISABLED", "true")
    from app.main import create_app

    json.dump(create_app().openapi(), sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write("\n")
