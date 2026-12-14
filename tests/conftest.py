"""
Runs the Poly Haven vault plugin's tests inside a Conflux checkout, with Conflux's own test fixtures (a fresh
database per test, users, a project). No test reaches the internet: Poly Haven's answers come from tests/fixtures/.

    CONFLUX_ROOT=../Conflux python -m pytest        (default: a Conflux folder next to this repository)
"""

import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN_DIR = os.path.join(REPO, "polyhaven")
FIXTURES = os.path.join(REPO, "tests", "fixtures")
CONFLUX_ROOT = os.path.abspath(os.environ.get("CONFLUX_ROOT") or os.path.join(REPO, "..", "Conflux"))
if not os.path.isfile(os.path.join(CONFLUX_ROOT, "core", "vault", "providers.py")):
    raise SystemExit(f"These tests need a Conflux checkout with Vault (DB v18+): set CONFLUX_ROOT "
                     f"(looked in {CONFLUX_ROOT})")
for path in (PLUGIN_DIR, CONFLUX_ROOT):
    if path not in sys.path:
        sys.path.insert(0, path)
os.chdir(CONFLUX_ROOT)  # Conflux finds its config and templates relative to its folder

from tests.conftest import *  # noqa: E402,F401,F403  Conflux's fixtures
