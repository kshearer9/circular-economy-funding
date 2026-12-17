"""Run every analysis that works from the data in this repository."""

import subprocess
import sys
from pathlib import Path

SCRIPTS = [
    "overview", "funders", "funding_types", "funding_per_project",
    "organisations", "collaboration_field", "organisation_network",
    "output_types",
]

for name in SCRIPTS:
    print(f"\n=== {name} ===", flush=True)
    script = Path(__file__).resolve().parent / "analysis" / f"{name}.py"
    subprocess.run([sys.executable, str(script)], check=True)
