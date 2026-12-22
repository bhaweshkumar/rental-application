import sys
from pathlib import Path

# The calculation package lives beside backend/ and the backend runs with cwd=backend/.
# shortcut: assumes the repo layout; replace with a packaged install if rental_platform
# is ever distributed separately.
_REPO_ROOT = str(Path(__file__).resolve().parents[2])
if _REPO_ROOT not in sys.path:
    sys.path.append(_REPO_ROOT)
