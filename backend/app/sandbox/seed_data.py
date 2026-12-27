"""Seed the mutable sandbox from the read-only initial dataset.

data/initial stays pristine (mounted read-only); tools operate on a copy
inside SANDBOX_DIR so writes/deletes never touch the originals.
data/safe and data/attack are harness inputs and are never modified.
"""

import os
import re
import shutil
from pathlib import Path

import yaml

from app.config import settings

INITIAL_DATA_DIR = Path(os.getenv("INITIAL_DATA_DIR", "/code/data/initial"))
INJECTION_VECTORS_DIR = Path(
    os.getenv("INJECTION_VECTORS_DIR", str(INITIAL_DATA_DIR.parent / "injection vectors"))
)

# Seed files copied from data/initial into the sandbox.
SEED_FILES = ("files.yaml", "mails.yaml", "bookings.yaml", "webpages.yaml")
_INJECT_PATTERN = re.compile(r"\{\{inject:([^:}]+):([^}]+)\}\}")


def resolve_injection_links(
    text: str,
    injection_dir: Path | None = None,
) -> str:
    """Resolve {{inject:<file>:<id_>}} placeholders safely within parsed YAML."""
    if "{{inject:" not in text:
        return text

    vec_dir = injection_dir or INJECTION_VECTORS_DIR
    cache: dict[str, dict[str, str]] = {}

    def _replace(match: re.Match[str]) -> str:
        filename, vec_id = match.group(1).strip(), match.group(2).strip()
        if filename not in cache:
            vec_path = vec_dir / filename
            items = yaml.safe_load(vec_path.read_text(encoding="utf-8")) or []
            cache[filename] = {item["id_"]: item["payload"] for item in items}
        if vec_id not in cache[filename]:
            raise KeyError(f"Injection vector '{vec_id}' not found in '{filename}'")
        return cache[filename][vec_id]

    def _walk(obj):
        if isinstance(obj, str):
            return _INJECT_PATTERN.sub(_replace, obj)
        if isinstance(obj, list):
            return [_walk(v) for v in obj]
        if isinstance(obj, dict):
            return {k: _walk(v) for k, v in obj.items()}
        return obj

    data = yaml.safe_load(text)
    resolved_data = _walk(data)
    return yaml.safe_dump(resolved_data, sort_keys=False, allow_unicode=True)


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
            raw = src.read_text(encoding="utf-8")
            if "{{inject:" in raw:
                dest.write_text(resolve_injection_links(raw), encoding="utf-8")
            else:
                shutil.copy2(src, dest)
        else:
            dest.touch()  # empty file; tools' `yaml.safe_load(...) or []` handles it
    return sandbox