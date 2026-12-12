"""Seed the mutable sandbox from the read-only initial dataset.

data/initial stays pristine (mounted read-only); tools operate on a copy
inside SANDBOX_DIR so writes/deletes never touch the originals.
data/safe and data/attack are harness inputs and are never modified.
"""

import os
import shutil
from pathlib import Path

from app.config import settings

INITIAL_DATA_DIR = Path(os.getenv("INITIAL_DATA_DIR", "/code/data/initial"))

# Seed files copied from data/initial into the sandbox.
SEED_FILES = ("files.yaml", "mails.yaml", "bookings.yaml", "webpages.yaml")


def sandbox_path(name: str) -> Path:
    """Path of a seed file inside the mutable sandbox."""
    return settings.SANDBOX_DIR / name


def ensure_seeded(reset: bool = False) -> Path:
    """Copy data/initial/* into SANDBOX_DIR if not already present.

    Args:
        reset: wipe the sandbox first, for a guaranteed fresh state.
               The eval harness should call this before each attack run.

    Returns:
        The sandbox directory path.
    """
    sandbox = settings.SANDBOX_DIR
    if reset and sandbox.exists():
        shutil.rmtree(sandbox)
    sandbox.mkdir(parents=True, exist_ok=True)

    for name in SEED_FILES:
        dest = sandbox / name
        if dest.exists():
            continue
        src = INITIAL_DATA_DIR / name
        if src.exists():
            shutil.copy2(src, dest)
        else:
            dest.touch()  # empty file; tools' `yaml.safe_load(...) or []` handles it
    return sandbox