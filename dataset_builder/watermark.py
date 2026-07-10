"""Tracks the last-pushed event timestamp per behavior so repeated `push`
runs (this pipeline is meant to run on a periodic timer) don't re-import
the same snapshots into Label Studio every time.

Event timestamps use DrowsyDriving's "%Y%m%d_%H%M%S" format, which sorts
lexicographically the same as chronologically, so plain string comparison
is enough — no datetime parsing needed.
"""

from __future__ import annotations

from pathlib import Path

from dataset_builder.eventos_csv import LoggedEvent


def read_watermark(dataset_dir: Path, behavior: str) -> str:
    path = _watermark_path(dataset_dir, behavior)
    return path.read_text().strip() if path.exists() else ""


def write_watermark(dataset_dir: Path, behavior: str, timestamp: str) -> None:
    path = _watermark_path(dataset_dir, behavior)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(timestamp)


def events_after_watermark(events: list[LoggedEvent], watermark: str) -> list[LoggedEvent]:
    return [e for e in events if e.timestamp > watermark]


def _watermark_path(dataset_dir: Path, behavior: str) -> Path:
    return dataset_dir / f".last_push_{behavior}.txt"
