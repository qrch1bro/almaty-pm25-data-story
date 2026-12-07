"""Reproduce the whole project from start to finish.

    python run_all.py              # use raw files already in data/raw
    python run_all.py --download   # download raw data first (3-6 min)

Steps: (optional) download -> build notebooks from notebooks/_src/*.py -> execute 01, 02, 03 in order.
"""
import subprocess
import sys
from pathlib import Path

import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from py_to_ipynb import convert  # noqa: E402

NOTEBOOKS = ["01_wrangling", "02_analysis", "03_forecast_model"]

if "--download" in sys.argv:
    subprocess.run([sys.executable, str(ROOT / "src" / "download_data.py")], check=True)

for name in NOTEBOOKS:
    src = ROOT / "notebooks" / "_src" / f"{name}.py"
    dst = ROOT / "notebooks" / f"{name}.ipynb"
    convert(str(src), str(dst))
    nb = nbformat.read(dst, as_version=4)
    print(f"running {dst.name} ...", flush=True)
    NotebookClient(nb, timeout=900, kernel_name="python3",
                   resources={"metadata": {"path": str(dst.parent)}}).execute()
    nbformat.write(nb, dst)
print("all notebooks executed successfully")

# refit the final model on all days for the small app (app/model.joblib)
subprocess.run([sys.executable, str(ROOT / "src" / "train_app_model.py")], check=True)
print("app model saved — start the app with: python -m streamlit run app/app.py")
