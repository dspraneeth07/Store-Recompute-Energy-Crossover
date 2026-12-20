import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cachecross import _paths  # noqa: E402,F401  (thread limits, and the repository root on the path)
