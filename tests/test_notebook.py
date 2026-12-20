"""The notebook runs from top to bottom, including the toy session and the check against the published numbers."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_notebook_runs_end_to_end(tmp_path):
    cells = json.loads((ROOT / "notebooks" / "experiment.ipynb").read_text(encoding="utf-8"))["cells"]
    source = "\n\n".join("".join(c["source"]) for c in cells if c["cell_type"] == "code")
    source = source.replace("from IPython.display import Image, display", "Image = display = lambda *a, **k: None")
    script = tmp_path / "notebook.py"
    script.write_text(source, encoding="utf-8")
    run = subprocess.run([sys.executable, str(script)], cwd=ROOT, env=dict(os.environ, MPLBACKEND="Agg", PYTHONIOENCODING="utf-8"), capture_output=True, text=True, timeout=600)
    assert run.returncode == 0, run.stderr[-3000:]
    assert "published verdict and interval reproduced" in run.stdout
