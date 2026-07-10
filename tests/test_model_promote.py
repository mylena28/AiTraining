import json
import subprocess
from pathlib import Path

import pytest

from model_promote import load_training_result, stage_branch


def _write_result(tmp_path: Path, behavior: str) -> Path:
    behavior_dir = tmp_path / "downloads" / behavior
    behavior_dir.mkdir(parents=True)
    (behavior_dir / f"{behavior}.onnx").write_bytes(b"fake-onnx-bytes")
    (behavior_dir / "metrics.json").write_text(
        json.dumps(
            {
                "behavior": behavior,
                "map50": 0.9,
                "precision": 0.88,
                "recall": 0.85,
                "num_train_images": 100,
                "num_val_images": 20,
                "baseline_map50": 0.8,
                "trained_at": "2026-07-10T00:00:00Z",
            }
        )
    )
    return tmp_path / "downloads"


def _init_repo(repo_path: Path) -> None:
    repo_path.mkdir()
    subprocess.run(["git", "init"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo_path, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repo_path, check=True)
    (repo_path / "detectors").mkdir()
    (repo_path / "README.md").write_text("placeholder\n")
    subprocess.run(["git", "add", "."], cwd=repo_path, check=True)
    subprocess.run(["git", "commit", "-m", "initial"], cwd=repo_path, check=True, capture_output=True)


def test_load_training_result_reads_metrics_and_onnx(tmp_path):
    downloads_dir = _write_result(tmp_path, "seatbelt")
    result = load_training_result(downloads_dir, "seatbelt")
    assert result.metrics["map50"] == 0.9
    assert result.onnx_path.exists()


def test_load_training_result_missing_files_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_training_result(tmp_path / "downloads", "seatbelt")


def test_stage_branch_commits_new_model_without_pushing(tmp_path):
    downloads_dir = _write_result(tmp_path, "seatbelt")
    result = load_training_result(downloads_dir, "seatbelt")
    repo_path = tmp_path / "drowsy_repo"
    _init_repo(repo_path)

    branch = stage_branch(result, repo_path)

    current_branch = subprocess.run(
        ["git", "branch", "--show-current"], cwd=repo_path, capture_output=True, text=True, check=True
    ).stdout.strip()
    assert current_branch == branch
    assert (repo_path / "detectors" / "seatbelt.onnx").read_bytes() == b"fake-onnx-bytes"
    remotes = subprocess.run(
        ["git", "remote"], cwd=repo_path, capture_output=True, text=True, check=True
    ).stdout
    assert remotes.strip() == ""  # no remote configured, so a push was never possible


def test_stage_branch_refuses_dirty_repo(tmp_path):
    downloads_dir = _write_result(tmp_path, "seatbelt")
    result = load_training_result(downloads_dir, "seatbelt")
    repo_path = tmp_path / "drowsy_repo"
    _init_repo(repo_path)
    (repo_path / "dirty.txt").write_text("uncommitted")

    with pytest.raises(RuntimeError):
        stage_branch(result, repo_path)
