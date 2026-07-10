"""Parse DrowsyDriving's eventos.csv logs (synced onto this Pi by
Wifi-AP/sync_backup.sh) into structured event records.

Schema reference: DrowsyDriving/utils/event_log.py (LOG_HEADER, RISK_BEHAVIORS).
Only the columns needed to build review tasks are read here — the per-behavior
_secs/_cnt columns are not used by this pipeline.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class LoggedEvent:
    timestamp: str
    alerts: tuple[str, ...]
    score: float
    state: str
    snapshot_path: Path
    day_dir: Path


def scan_backup_path(backup_path: Path) -> list[LoggedEvent]:
    """Walk every logs/YYYY-MM-DD/ subfolder under the synced backup path."""
    events: list[LoggedEvent] = []
    for day_dir in sorted(backup_path.glob("*")):
        if day_dir.is_dir():
            events.extend(parse_day_dir(day_dir))
    return events


def parse_day_dir(day_dir: Path) -> list[LoggedEvent]:
    """Read eventos.csv from a single logs/YYYY-MM-DD/ folder.

    A day with no eventos.csv (e.g. only video clips, no alerts fired)
    yields an empty list rather than raising.
    """
    csv_path = day_dir / "eventos.csv"
    if not csv_path.exists():
        return []
    with csv_path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    return [_row_to_event(row, day_dir) for row in rows]


def events_for_behavior(events: list[LoggedEvent], alert_tag: str) -> list[LoggedEvent]:
    """Filter events whose alerts include the given tag (e.g. 'no_seatbelt')."""
    return [e for e in events if alert_tag in e.alerts]


def _row_to_event(row: dict[str, str], day_dir: Path) -> LoggedEvent:
    alerts = tuple(a.strip() for a in row["alerts"].split(";") if a.strip())
    return LoggedEvent(
        timestamp=row["timestamp"],
        alerts=alerts,
        score=float(row["score"]),
        state=row["state"],
        snapshot_path=day_dir / row["snapshot"],
        day_dir=day_dir,
    )
