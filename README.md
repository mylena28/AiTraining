# AiTraining

Pipeline de retreinamento com correção humana para os classificadores
próprios do [DrowsyDriving](../DrowsyDriving) (`seatbelt.onnx`,
`smoking_detection.onnx`). Roda no **Pi de backup** — o terceiro Raspberry
Pi para onde o `Wifi-AP/sync_backup.sh` já replica os dados capturados
(`logs/YYYY-MM-DD/*.jpg`, `eventos.csv`, `*_video.avi`).

## Por que este projeto existe

O DrowsyDriving grava um snapshot + uma linha em `eventos.csv` toda vez que
um comportamento perigoso é detectado, mas não existe hoje nenhum jeito de
marcar uma detecção como errada, nem qualquer script de treino para os
modelos `seatbelt.onnx`/`smoking_detection.onnx` — são modelos customizados
sem dataset versionado em lugar nenhum. Este projeto fecha esse loop:

```
DrowsyDriving (captura) → Wifi-AP (sync_backup.sh) → Pi de backup (aqui)
  → Label Studio (revisão humana)
  → dataset-builder (monta dataset YOLO com as correções)
  → drive_sync.sh push (Google Drive)
  → Colab (treino manual, GPU grátis)
  → drive_sync.sh pull (modelo + métricas de volta)
  → model_promote.py (relatório + branch local, revisão humana)
  → git push manual → Wifi-AP/update_models.sh (já existe) faz o deploy
```

O deploy final continua manual por decisão de projeto: um modelo
retreinado com dados ruins pode piorar a detecção de segurança, então
sempre há uma revisão humana antes de qualquer `git push` para o repositório
do DrowsyDriving.

## Componentes

| Arquivo/pasta | O que faz |
|---|---|
| `docker-compose.yml` | Sobe o Label Studio, apontando para `BACKUP_PATH` (somente leitura) |
| `dataset_builder/` | Lê `eventos.csv`, envia pré-anotações para o Label Studio, exporta anotações revisadas como dataset YOLO |
| `drive_sync.sh` | `push`/`pull` de dataset e modelo via `rclone` (Google Drive) |
| `colab/retrain_seatbelt.ipynb`, `colab/retrain_smoking.ipynb` | Notebooks versionados, executados manualmente no Colab |
| `model_promote.py` | Baixa modelo treinado, mostra relatório, cria branch local (nunca dá push) |

## Setup no Pi de backup

### 1. Variáveis de ambiente

```bash
cp .env.example .env
# preencher BACKUP_PATH (mesmo valor de Wifi-AP/backup.conf BACKUP_PATH),
# LABEL_STUDIO_API_KEY (gerada depois de subir o Label Studio),
# RCLONE_REMOTE/DRIVE_FOLDER, DROWSY_REPO_PATH.
```

### 2. Label Studio

```bash
docker compose up -d label-studio
```

Acesse `http://<pi-backup>:8081`, crie um usuário e gere uma API key em
*Account & Settings*. Cole a key em `LABEL_STUDIO_API_KEY` no `.env`.

Crie **dois projetos** manualmente (o `dataset_builder` só importa/exporta
tarefas, não cria projetos), um por comportamento, com o *Labeling
Interface* abaixo. Os títulos dos projetos precisam bater exatamente com
`dataset_builder/cli.py::BEHAVIOR_PROJECTS`.

**Projeto "DrowsyDriving - Cinto de seguranca"** — `SeatbeltDetector`
dispara `no_seatbelt` quando **nada** é detectado, então a maioria das
tarefas são candidatas a falso negativo (cinto presente, mas não
detectado):

```xml
<View>
  <Image name="image" value="$image"/>
  <Choices name="model_claim" toName="image" choice="single">
    <Choice value="erro_cinto_ausente"/>
  </Choices>
  <Choices name="veredito" toName="image" choice="single" required="true">
    <Choice value="correto_sem_cinto"/>
    <Choice value="erro_cinto_presente"/>
  </Choices>
  <RectangleLabels name="caixa" toName="image">
    <Label value="seatbelt" background="green"/>
  </RectangleLabels>
</View>
```

**Projeto "DrowsyDriving - Fumo ao volante"** — `SmokingDetector` dispara
`smoking` quando algo **é** detectado, então a maioria das tarefas são
candidatas a falso positivo:

```xml
<View>
  <Image name="image" value="$image"/>
  <Choices name="model_claim" toName="image" choice="single">
    <Choice value="candidato_fumo"/>
  </Choices>
  <Choices name="veredito" toName="image" choice="single" required="true">
    <Choice value="correto_fumando"/>
    <Choice value="falso_positivo"/>
  </Choices>
  <RectangleLabels name="caixa" toName="image">
    <Label value="cigarro" background="red"/>
  </RectangleLabels>
</View>
```

Em ambos os projetos, habilite **Cloud Storage → Local files** e aponte
para `/label-studio/data/backup` (o `BACKUP_PATH` montado no container),
para o Label Studio conseguir servir as imagens.

O `model_claim` já vem preenchido pela pré-anotação do `dataset_builder`
(o que o modelo alegou); o revisor sempre marca `veredito` e desenha a
caixa quando o comportamento realmente aparece na imagem — `eventos.csv`
não guarda a caixa original do modelo, só que um alerta disparou.

### 3. rclone (Google Drive)

```bash
sudo apt install rclone
rclone config   # criar remote "gdrive" (nome deve bater com RCLONE_REMOTE)
```

### 4. Python

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Uso

```bash
# 1. Enviar snapshots novos para revisão humana
python -m dataset_builder.cli push seatbelt
python -m dataset_builder.cli push smoking

# 2. Revisar no Label Studio (http://<pi-backup>:8081)

# 3. Montar o dataset YOLO com o que já foi revisado
python -m dataset_builder.cli export seatbelt

# 4. Subir o dataset para o Drive
./drive_sync.sh push seatbelt

# 5. Abrir colab/retrain_seatbelt.ipynb no Colab e rodar (Runtime > Run all,
#    com GPU). Ele grava o .onnx + metrics.json de volta no Drive.

# 6. Baixar o resultado
./drive_sync.sh pull seatbelt

# 7. Revisar e preparar o deploy (não publica sozinho)
python model_promote.py seatbelt --repo-path /mnt/nvme/Monitoramento/DrowsyDriving
# revisar o diff, depois:
#   cd /mnt/nvme/Monitoramento/DrowsyDriving && git push origin retrain/seatbelt-...
```

Passos 1 e 3 podem ser agendados via `systemd timer`/`cron` no host (fora
do Docker, mesmo padrão do `Wifi-AP/wifi_manager.sh` para
`sync_backup.sh`/`update_models.sh`) — os passos 5-7 continuam manuais por
design.

## Riscos / pontos em aberto

- **Transporte DrowsyDriving Pi → Wifi-AP Pi**: o mecanismo que leva os
  dados do Pi do veículo até o `IMAGE_DIR` do Wifi-AP não está em nenhum
  dos dois repositórios — confirme que está funcionando antes de depender
  deste pipeline, senão o dataset de treino fica desatualizado.
- **Hardware do Pi de backup**: Label Studio (Postgres embutido) pede mais
  RAM/disco do que esse Pi usa hoje (só recebia `rsync`). Prefira
  `/mnt/nvme` (mesmo padrão dos outros projetos) a cartão SD.
- **Poucos exemplos "corretos"**: `SnapshotLogger` só salva frame quando um
  alerta dispara — não há capturas de "cinto colocado corretamente" ou
  "sem fumo" para balancear o dataset. As correções feitas no Label Studio
  (marcando falso positivo/negativo) são hoje a única fonte de exemplos
  negativos de verdade.
