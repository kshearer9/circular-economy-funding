"""
Locations of the full dataset, which is not included in this repository.
Importing this also makes the shared modules in analysis/ importable.

CE_FULL_DATA points at the folder of reviewed sector files, and CE_GTR_DATA at
the data folder of a local ce-gtr-data checkout.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

REPO_ROOT = Path(__file__).resolve().parents[2]


def _folder(variable: str, repos: tuple, subfolder: str) -> Path:
    """The environment variable if set, otherwise a neighbouring checkout."""
    if variable in os.environ:
        return Path(os.environ[variable]).expanduser().resolve()
    candidates = [REPO_ROOT.parent / repo / subfolder for repo in repos]
    return next((c for c in candidates if c.is_dir()), candidates[0])


FULL_DATA_DIR = _folder("CE_FULL_DATA", ("ce-sector-analysis", "sector-analysis"),
                        "output/final")
CE_GTR_DATA = _folder("CE_GTR_DATA", ("ce-gtr-data", "team-code"), "data")
