## Execution environment

- Roda em produção **no Pi de backup** (o destino do
  `Wifi-AP/sync_backup.sh`), não no Pi do DrowsyDriving nem no Pi do
  Wifi-AP. Ver README.md para a arquitetura completa do pipeline.
- `label-studio` roda em Docker (`docker-compose.yml`); `drive_sync.sh` e
  os comandos de `dataset_builder/cli.py` rodam fora do Docker, disparados
  por `systemd timer`/`cron` — mesma separação host vs container que o
  Wifi-AP já usa entre `gallery.py` (container) e
  `wifi_manager.sh`/`sync_backup.sh`/`update_models.sh` (host).
- O treino em si (notebooks em `colab/`) **não roda neste repositório** —
  é executado manualmente pelo usuário no Google Colab. Não existe API
  oficial para disparar notebooks Colab sem interação; não tente
  automatizar isso.
- `model_promote.py` nunca dá `git push`. Ele só prepara uma branch commitada
  localmente no checkout do DrowsyDriving — publicar é sempre decisão
  manual do usuário. Não remova essa barreira ao propor mudanças: um
  modelo retreinado com dados ruins pode piorar a detecção de segurança.

## Code style

- Segue as convenções do DrowsyDriving (projeto irmão, mesmo domínio):
  funções de 4-20 linhas, arquivos abaixo de 500 linhas, type hints
  explícitos em toda assinatura, `dataclass`/`TypedDict` em vez de `dict`
  cru (exceto para payloads de API externa, como o JSON do Label Studio).
- Nomes específicos e únicos — evitar `data`, `handler`, `Manager`.
- Early return em vez de `if` aninhado.
- Formatação: `black`.

## Comentários

- Escreva o PORQUÊ, não o QUÊ — em especial nas partes onde o formato de
  dados do Label Studio (percentual, top-left) diverge do formato YOLO
  (fração, centro), ou onde `eventos.csv` não tem a informação que
  parecia óbvia ter (ex.: não guarda a caixa original do modelo).

## Tests

- `pytest`, fixtures em `tests/fixtures/` (um dia de captura de exemplo).
- Mockar I/O externo (Label Studio API, `rclone`, `git`) com fakes/mocks
  nomeados — não bater na rede/hardware real em teste automatizado.
- Rodar com: `pytest` (a partir da raiz do projeto; `pytest.ini` já
  configura `pythonpath = .` para os imports de `dataset_builder` e
  `model_promote`).

## Estrutura

- `dataset_builder/` — `eventos_csv.py` (parse), `label_studio_sync.py`
  (push/pull via API), `dataset_export.py` (monta dataset YOLO),
  `watermark.py` (evita reimportar a mesma tarefa), `cli.py` (orquestra).
- `drive_sync.sh` — único ponto de contato com o Google Drive (via
  `rclone`); não duplicar chamadas de `rclone` em outro lugar.
- `colab/` — notebooks versionados, mas executados fora deste repo.
- `model_promote.py` — único ponto que toca o checkout do DrowsyDriving.

## Segurança

- `.env`, `label_studio_data/`, `datasets/`, `drive_downloads/` e `*.onnx`
  nunca são commitados (ver `.gitignore`).
- `LABEL_STUDIO_API_KEY` e credenciais do `rclone` (`rclone config`) ficam
  fora deste repo — nunca hardcoded em código ou notebook.

## Git

- Nunca commitar sem pedido explícito do usuário.
- `model_promote.py` cria branches `retrain/<behavior>-<timestamp>` — não
  automatizar o push dessas branches.
