"""Manual promotion step: read a Colab-trained model pulled onto the Pi by
drive_sync.sh, print a comparison report, and — only with explicit human
confirmation — stage it as a new branch in a local DrowsyDriving checkout.

Never runs `git push`. The human reviews the diff and pushes themselves;
from there Wifi-AP/update_models.sh (already in production) picks it up
via its own git pull + docker rebuild.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

_MODEL_FILENAMES = {"seatbelt": "seatbelt.onnx", "smoking": "smoking_detection.onnx"}


@dataclass(frozen=True)
class TrainingResult:
    behavior: str
    onnx_path: Path
    metrics: dict


def load_training_result(downloads_dir: Path, behavior: str) -> TrainingResult:
    behavior_dir = downloads_dir / behavior
    metrics_path = behavior_dir / "metrics.json"
    onnx_path = behavior_dir / f"{behavior}.onnx"
    if not metrics_path.exists() or not onnx_path.exists():
        raise FileNotFoundError(
            f"Esperava {onnx_path} e {metrics_path} — rode "
            f"'./drive_sync.sh pull {behavior}' primeiro"
        )
    return TrainingResult(behavior=behavior, onnx_path=onnx_path, metrics=json.loads(metrics_path.read_text()))


def print_report(result: TrainingResult) -> None:
    m = result.metrics
    print(f"\n=== Modelo retreinado: {result.behavior} ===")
    print(f"Treinado em: {m.get('trained_at', '?')}")
    print(f"Imagens (train/val): {m.get('num_train_images', '?')}/{m.get('num_val_images', '?')}")
    print(f"mAP50: {m.get('map50', '?')}  precision: {m.get('precision', '?')}  recall: {m.get('recall', '?')}")
    _print_baseline_delta(m)


def _print_baseline_delta(metrics: dict) -> None:
    baseline = metrics.get("baseline_map50")
    if baseline is None or "map50" not in metrics:
        return
    delta = metrics["map50"] - baseline
    sign = "+" if delta >= 0 else ""
    print(f"Baseline mAP50: {baseline}  (delta: {sign}{delta:.4f})")


def stage_branch(result: TrainingResult, repo_path: Path) -> str:
    """Copy the new .onnx into the DrowsyDriving checkout on a fresh
    branch, committed but not pushed. Returns the branch name."""
    _require_clean_repo(repo_path)
    branch = f"retrain/{result.behavior}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    _run_git(repo_path, ["checkout", "-b", branch])
    dest = repo_path / "detectors" / _MODEL_FILENAMES[result.behavior]
    dest.write_bytes(result.onnx_path.read_bytes())
    _run_git(repo_path, ["add", str(dest.relative_to(repo_path))])
    _run_git(repo_path, ["commit", "-m", f"retrain: atualiza modelo de {result.behavior}"])
    return branch


def _require_clean_repo(repo_path: Path) -> None:
    status = subprocess.run(
        ["git", "status", "--porcelain"], cwd=repo_path, capture_output=True, text=True, check=True
    )
    if status.stdout.strip():
        raise RuntimeError(f"{repo_path} tem alteracoes nao commitadas — resolva antes de promover um modelo")


def _run_git(repo_path: Path, args: list[str]) -> None:
    subprocess.run(["git", *args], cwd=repo_path, check=True)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    result = load_training_result(args.downloads_dir, args.behavior)
    print_report(result)
    if not args.yes and not _confirm():
        print("Cancelado — nada foi alterado.")
        return 0
    branch = stage_branch(result, args.repo_path)
    print(f"\nBranch '{branch}' criada e commitada em {args.repo_path}.")
    print(f"Revise o diff e rode 'git push origin {branch}' manualmente quando estiver satisfeito.")
    return 0


def _confirm() -> bool:
    answer = input("\nCriar branch com esse modelo no checkout do DrowsyDriving? [y/N] ")
    return answer.strip().lower() == "y"


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Promove um modelo retreinado (revisao manual, sem git push)")
    parser.add_argument("behavior", choices=list(_MODEL_FILENAMES))
    parser.add_argument("--downloads-dir", type=Path, default=Path("./drive_downloads"))
    parser.add_argument("--repo-path", type=Path, required=True, help="Checkout local do repo DrowsyDriving")
    parser.add_argument("--yes", action="store_true", help="Pula a confirmacao interativa")
    return parser.parse_args(argv)


if __name__ == "__main__":
    sys.exit(main())
