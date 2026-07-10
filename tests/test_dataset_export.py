from pathlib import Path

from dataset_builder.dataset_export import YoloDataset, _region_to_yolo_box, build_yolo_dataset

FIXTURES = Path(__file__).parent / "fixtures"


def _task(filename: str, has_box: bool) -> dict:
    image_url = f"http://ls/data/local-files/?d=2026-07-01/{filename}"
    if has_box:
        result = [
            {
                "type": "rectanglelabels",
                "value": {"x": 10.0, "y": 20.0, "width": 30.0, "height": 40.0, "rectanglelabels": ["seatbelt"]},
            }
        ]
    else:
        result = [{"type": "choices", "value": {"choices": ["correto_sem_cinto"]}}]
    return {"data": {"image": image_url}, "annotations": [{"result": result}]}


def _find_label(dataset: YoloDataset, name: str) -> Path:
    for split in ("train", "val"):
        candidate = dataset.labels_dir(split) / name
        if candidate.exists():
            return candidate
    raise AssertionError(f"label file {name} not found in either split")


def test_region_to_yolo_box_converts_percent_to_fraction():
    cx, cy, w, h = _region_to_yolo_box({"x": 10.0, "y": 20.0, "width": 30.0, "height": 40.0})
    assert w == 0.3
    assert h == 0.4
    assert cx == 0.25
    assert cy == 0.4


def test_build_yolo_dataset_writes_positive_and_negative_examples(tmp_path):
    tasks = [
        _task("20260701_080000_no_seatbelt.jpg", has_box=True),
        _task("20260701_081500_smoking.jpg", has_box=False),
    ]

    dataset = build_yolo_dataset(tasks, FIXTURES, "seatbelt", tmp_path)

    assert len(list(dataset.root.glob("images/*/*.jpg"))) == 2

    positive_label = _find_label(dataset, "20260701_080000_no_seatbelt.txt")
    negative_label = _find_label(dataset, "20260701_081500_smoking.txt")
    assert positive_label.read_text().strip().startswith("0 ")
    assert negative_label.read_text().strip() == ""

    data_yaml = (dataset.root / "data.yaml").read_text()
    assert "names:" in data_yaml
    assert "seatbelt" in data_yaml


def test_build_yolo_dataset_skips_missing_images(tmp_path):
    tasks = [_task("does_not_exist.jpg", has_box=True)]

    dataset = build_yolo_dataset(tasks, FIXTURES, "seatbelt", tmp_path)

    assert list(dataset.root.glob("images/*/*.jpg")) == []
