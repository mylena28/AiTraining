#!/bin/bash
# Sincroniza datasets/modelos com o Google Drive via rclone.
# Uso: drive_sync.sh push <seatbelt|smoking>   # sobe o dataset revisado
#      drive_sync.sh pull <seatbelt|smoking>   # baixa modelo + metricas
#
# push roda depois do dataset-builder gerar um dataset revisado; pull roda
# depois de treinar manualmente no Colab, para trazer o .onnx + metrics.json
# de volta pro Pi (consumidos por model_promote.py).

ENV_FILE="$(dirname "$0")/.env"
LOG="/var/log/ai_training.log"
LOCK="/var/run/drive_sync.lock"

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] [drive-sync] $1" | tee -a "$LOG"; }

if [ -f "$LOCK" ] && kill -0 "$(cat "$LOCK")" 2>/dev/null; then
    log "Sync ja em andamento (PID $(cat "$LOCK")) — ignorando chamada."
    exit 0
fi
echo $$ > "$LOCK"
trap 'rm -f "$LOCK"' EXIT

[ -f "$ENV_FILE" ] && source "$ENV_FILE"

RCLONE_REMOTE="${RCLONE_REMOTE:-gdrive}"
DRIVE_FOLDER="${DRIVE_FOLDER:-AiTraining}"
DATASET_DIR="${DATASET_DIR:-./datasets}"
DOWNLOADS_DIR="${DOWNLOADS_DIR:-./drive_downloads}"

usage() {
    echo "Uso: $0 push <seatbelt|smoking>   # sobe o dataset revisado pro Drive"
    echo "     $0 pull <seatbelt|smoking>   # baixa modelo + metricas treinados do Drive"
    exit 1
}

_require_rclone() {
    command -v rclone >/dev/null 2>&1 || { log "rclone nao instalado — veja README.md"; exit 1; }
}

push_dataset() {
    local behavior="$1"
    local src="$DATASET_DIR/$behavior"
    [ -d "$src" ] || { log "Dataset nao encontrado: $src — rode 'python -m dataset_builder.cli export $behavior' primeiro"; exit 1; }
    log "Enviando dataset de $behavior para $RCLONE_REMOTE:$DRIVE_FOLDER/$behavior/dataset"
    rclone sync "$src" "$RCLONE_REMOTE:$DRIVE_FOLDER/$behavior/dataset" --progress 2>&1 | tee -a "$LOG"
    if [ "${PIPESTATUS[0]}" -eq 0 ]; then
        log "Push concluido."
    else
        log "Push falhou."
        exit 1
    fi
}

pull_model() {
    local behavior="$1"
    local dest="$DOWNLOADS_DIR/$behavior"
    mkdir -p "$dest"
    log "Baixando modelo treinado de $RCLONE_REMOTE:$DRIVE_FOLDER/$behavior/results para $dest"
    rclone sync "$RCLONE_REMOTE:$DRIVE_FOLDER/$behavior/results" "$dest" --progress 2>&1 | tee -a "$LOG"
    if [ "${PIPESTATUS[0]}" -eq 0 ]; then
        log "Pull concluido."
    else
        log "Pull falhou."
        exit 1
    fi
}

_require_rclone

case "$1" in
    push) [ -n "$2" ] || usage; push_dataset "$2" ;;
    pull) [ -n "$2" ] || usage; pull_model "$2" ;;
    *) usage ;;
esac
