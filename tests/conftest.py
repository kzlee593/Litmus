"""Shared test setup. All tests run offline: no Google API is ever called."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)  # cache.py and example_response.json use paths relative to the repo root
