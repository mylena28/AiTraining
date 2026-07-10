"""Push DrowsyDriving snapshots into Label Studio as review tasks, and pull
back the human-reviewed annotations once corrected.

eventos.csv only records that an alert fired, not the model's raw bounding
box, so there is nothing precise to pre-fill geometrically — pre-annotation
is limited to a Choice hint ("modelo detectou X"). The reviewer always
draws or confirms the box themselves in Label Studio (see README.md for the
label config used per project).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import requests

from dataset_builder.eventos_csv import LoggedEvent


@dataclass(frozen=True)
class LabelStudioConfig:
    base_url: str
    api_key: str
    local_files_root: Path


def find_project_id(cfg: LabelStudioConfig, title: str) -> int | None:
    """Look up an existing project by title; None if not created yet.

    Projects are created once by hand in the Label Studio UI using the
    label config documented in README.md — this pipeline only imports/
    exports tasks, it doesn't manage project setup.
    """
    resp = requests.get(
        f"{cfg.base_url}/api/projects", headers=_headers(cfg), params={"title": title}
    )
    resp.raise_for_status()
    for project in resp.json().get("results", []):
        if project["title"] == title:
            return project["id"]
    return None


def push_predictions(
    cfg: LabelStudioConfig, project_id: int, events: list[LoggedEvent], model_choice: str
) -> int:
    """Import one review task per event, pre-filled with the model's claim.

    Returns the number of tasks imported. Callers are responsible for only
    passing events not yet imported (see dataset_builder.watermark).
    """
    tasks = [_event_to_task(cfg, event, model_choice) for event in events]
    if not tasks:
        return 0
    resp = requests.post(
        f"{cfg.base_url}/api/projects/{project_id}/import", headers=_headers(cfg), json=tasks
    )
    resp.raise_for_status()
    return len(tasks)


def pull_reviewed_tasks(cfg: LabelStudioConfig, project_id: int) -> list[dict[str, Any]]:
    """Export tasks that have at least one human annotation (i.e. reviewed)."""
    resp = requests.get(
        f"{cfg.base_url}/api/projects/{project_id}/export",
        headers=_headers(cfg),
        params={"exportType": "JSON"},
    )
    resp.raise_for_status()
    return [t for t in resp.json() if t.get("annotations")]


def _headers(cfg: LabelStudioConfig) -> dict[str, str]:
    return {"Authorization": f"Token {cfg.api_key}"}


def _event_to_task(cfg: LabelStudioConfig, event: LoggedEvent, model_choice: str) -> dict[str, Any]:
    relative = event.snapshot_path.relative_to(cfg.local_files_root)
    image_url = f"{cfg.base_url}/data/local-files/?d={relative.as_posix()}"
    return {
        "data": {"image": image_url, "timestamp": event.timestamp, "alerts": list(event.alerts)},
        "predictions": [
            {
                "model_version": "eventos_csv",
                "result": [
                    {
                        "type": "choices",
                        "from_name": "model_claim",
                        "to_name": "image",
                        "value": {"choices": [model_choice]},
                    }
                ],
            }
        ],
    }
