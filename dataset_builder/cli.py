"""CLI entry point for the dataset-builder pipeline.

Usage:
    python -m dataset_builder.cli push seatbelt|smoking
    python -m dataset_builder.cli export seatbelt|smoking

`push` sends new snapshots (since the last run) to Label Studio for human
review. `export` pulls whatever has been reviewed so far and builds a YOLO
dataset under DATASET_DIR/<behavior>, ready for drive_sync.sh to upload.
"""

from __future__ import annotations

import argparse
import sys

from dataset_builder.config import Settings, load_settings
from dataset_builder.dataset_export import build_yolo_dataset
from dataset_builder.eventos_csv import events_for_behavior, scan_backup_path
from dataset_builder.label_studio_sync import (
    LabelStudioConfig,
    find_project_id,
    pull_reviewed_tasks,
    push_predictions,
)
from dataset_builder.watermark import events_after_watermark, read_watermark, write_watermark

BEHAVIOR_PROJECTS = {
    "seatbelt": {
        "alert_tag": "no_seatbelt",
        "project_title": "DrowsyDriving - Cinto de seguranca",
        "choice": "erro_cinto_ausente",
    },
    "smoking": {
        "alert_tag": "smoking",
        "project_title": "DrowsyDriving - Fumo ao volante",
        "choice": "candidato_fumo",
    },
}


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    settings = load_settings()
    project = BEHAVIOR_PROJECTS[args.behavior]
    ls_config = LabelStudioConfig(
        base_url=settings.label_studio_url,
        api_key=settings.label_studio_api_key,
        local_files_root=settings.backup_path,
    )
    project_id = find_project_id(ls_config, project["project_title"])
    if project_id is None:
        print(
            f"Projeto '{project['project_title']}' nao existe no Label Studio ainda"
            " — crie manualmente com o label config documentado em README.md"
        )
        return 1
    if args.command == "push":
        return _run_push(ls_config, project_id, project, settings, args.behavior)
    return _run_export(ls_config, project_id, args.behavior, settings)


def _run_push(
    ls_config: LabelStudioConfig, project_id: int, project: dict, settings: Settings, behavior: str
) -> int:
    events = scan_backup_path(settings.backup_path)
    matching = events_for_behavior(events, project["alert_tag"])
    watermark = read_watermark(settings.dataset_dir, behavior)
    new_events = events_after_watermark(matching, watermark)
    count = push_predictions(ls_config, project_id, new_events, project["choice"])
    if new_events:
        write_watermark(settings.dataset_dir, behavior, max(e.timestamp for e in new_events))
    print(f"{count} tarefas novas enviadas para o Label Studio (projeto {project_id})")
    return 0


def _run_export(ls_config: LabelStudioConfig, project_id: int, behavior: str, settings: Settings) -> int:
    tasks = pull_reviewed_tasks(ls_config, project_id)
    output_dir = settings.dataset_dir / behavior
    dataset = build_yolo_dataset(tasks, settings.backup_path, behavior, output_dir)
    print(f"Dataset YOLO gerado em {dataset.root} ({len(tasks)} tarefas revisadas)")
    return 0


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Pipeline de dataset para retreinamento")
    parser.add_argument("command", choices=["push", "export"])
    parser.add_argument("behavior", choices=list(BEHAVIOR_PROJECTS))
    return parser.parse_args(argv)


if __name__ == "__main__":
    sys.exit(main())
