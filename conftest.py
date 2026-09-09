# conftest.py (repo root)
"""
Ensures the project root is always importable as `config`, `agents.*`,
`graph.*`, `api.*`, `tools.*`, `rag.*` — regardless of the directory pytest
is invoked from. Pytest always loads a root-level conftest.py first, which
makes this the single reliable place to fix up sys.path.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
