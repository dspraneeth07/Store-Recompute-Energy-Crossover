"""Locations used by the package, and the thread limits that must be set before NumPy loads."""
import os
import sys
from pathlib import Path

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

EXPERIMENT_ROOT = Path(__file__).resolve().parents[2]
# In the public repository the shared modules sit next to src/; in the research workspace they sit two levels higher.
REPO_ROOT = EXPERIMENT_ROOT if (EXPERIMENT_ROOT / "shared").is_dir() else Path(__file__).resolve().parents[4]
RESULTS = Path(os.environ.get("CACHECROSS_RESULTS", EXPERIMENT_ROOT / "results"))
SCRATCH = Path(os.environ.get("CACHECROSS_SCRATCH", Path.home() / ".cache" / "cachecross"))
DATA_CACHES = [SCRATCH, Path.home() / ".cache" / "noisecoin", Path.home() / ".cache" / "fisherglide"]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
