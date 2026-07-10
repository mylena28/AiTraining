"""Convert human-reviewed Label Studio exports into an Ultralytics YOLO
dataset (images/{train,val} + labels/{train,val} + data.yaml), ready to
hand to the Colab notebooks in colab/ for fine-tuning.

Tasks with no drawn RectangleLabels region become negative examples (empty
label file) — required so the model also learns what a *correct* frame
looks like, not just what to flag.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_RECTANGLE_TYPE = "rectanglelabels"
_VAL_EVERY = 5  # every 5th reviewed task goes to the validation split


@dataclass(frozen=True)
class YoloDataset:
    root: Path
    class_name: str

    def images_dir(self, split: str) -> Path:
        return self.root / "images" / split

    def labels_dir(self, split: str) -> Path:
        return self.root / "labels" / split


def build_yolo_dataset(
    tasks: list[dict[str, Any]], local_files_root: Path, class_name: str, output_dir: Path
) -> YoloDataset:
    dataset = YoloDataset(output_dir, class_name)
    for split in ("train", "val"):
        dataset.images_dir(split).mkdir(parents=True, exist_ok=True)
        dataset.labels_dir(split).mkdir(parents=True, exist_ok=True)
    for i, task in enumerate(tasks):
        split = "val" if i % _VAL_EVERY == 0 else "train"
        _write_task(task, local_files_root, dataset, split)
    _write_data_yaml(dataset)
    return dataset


def _write_task(task: dict[str, Any], local_files_root: Path, dataset: YoloDataset, split: str) -> None:
    image_path = _resolve_image_path(task, local_files_root)
    if image_path is None or not image_path.exists():
        return
    shutil.copy(image_path, dataset.images_dir(split) / image_path.name)
    boxes = _extract_boxes(task)
    label_lines = [f"0 {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}" for cx, cy, w, h in boxes]
    (dataset.labels_dir(split) / f"{image_path.stem}.txt").write_text("\n".join(label_lines))


def _resolve_image_path(task: dict[str, Any], local_files_root: Path) -> Path | None:
    image_url = task.get("data", {}).get("image", "")
    marker = "?d="
    if marker not in image_url:
        return None
    relative = image_url.split(marker, 1)[1]
    return local_files_root / relative


def _extract_boxes(task: dict[str, Any]) -> list[tuple[float, float, float, float]]:
    boxes = []
    for annotation in task.get("annotations", []):
        for region in annotation.get("result", []):
            if region.get("type") == _RECTANGLE_TYPE:
                boxes.append(_region_to_yolo_box(region["value"]))
    return boxes


def _region_to_yolo_box(value: dict[str, Any]) -> tuple[float, float, float, float]:
    """Label Studio gives top-left x/y/width/height as percentages (0-100);
    YOLO wants center x/y/width/height as fractions (0-1)."""
    w = value["width"] / 100.0
    h = value["height"] / 100.0
    cx = value["x"] / 100.0 + w / 2.0
    cy = value["y"] / 100.0 + h / 2.0
    return cx, cy, w, h


def _write_data_yaml(dataset: YoloDataset) -> None:
    content = (
        f"path: {dataset.root}\n"
        "train: images/train\n"
        "val: images/val\n"
        f"names:\n  0: {dataset.class_name}\n"
    )
    (dataset.root / "data.yaml").write_text(content)
