import sys
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.append(str(PROJECT_ROOT))

from app.main import run_pipeline

inspection = PROJECT_ROOT / "data" / "uploads" / "inspection_report.pdf"
thermal = PROJECT_ROOT / "data" / "uploads" / "thermal_report.pdf"

if not inspection.exists() or not thermal.exists():
    print("Files missing")
    sys.exit(1)

res = run_pipeline(inspection, thermal)
print("Success:", res["status"])
print("Generated JSON:", res["json"])
