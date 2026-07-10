"""Environment-driven configuration, loaded once at process start."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    backup_path: Path
    label_studio_url: str
    label_studio_api_key: str
    dataset_dir: Path


def load_settings() -> Settings:
    return Settings(
        backup_path=Path(_require_env("BACKUP_PATH")),
        label_studio_url=_require_env("LABEL_STUDIO_URL").rstrip("/"),
        label_studio_api_key=_require_env("LABEL_STUDIO_API_KEY"),
        dataset_dir=Path(os.environ.get("DATASET_DIR", "./datasets")),
    )


def _require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Env var {name!r} ausente — copie .env.example para .env e preencha")
    return value
