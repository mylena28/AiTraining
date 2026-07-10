# Checklist de validação no Pi de backup

Pontos a conferir na primeira vez que você tiver acesso (SSH ou local) ao
Pi de backup para validar que este pipeline pode rodar nele. Marque cada
item antes de considerar o setup do README.md concluído.

## 1. Identidade e dados de entrada

- [ ] `Wifi-AP/backup.conf` no Pi do Wifi-AP tem `BACKUP_HOST` apontando
      para este Pi, e `BACKUP_PATH` definido (ex.: `/home/pi/backup` ou
      `/mnt/nvme/...`).
- [ ] O mesmo caminho existe neste Pi e **já tem dados** — confira com
      `ls <BACKUP_PATH>` se existem pastas `YYYY-MM-DD/`.
- [ ] Dentro de pelo menos uma pasta `YYYY-MM-DD/`, existe `eventos.csv`
      não vazio e os `.jpg`/`.avi` referenciados nele realmente estão lá
      (`snapshot` na CSV bate com um arquivo no disco).
- [ ] O `rsync` do `Wifi-AP/sync_backup.sh` está rodando de fato (veja
      `/var/log/wifi_manager.log` no Pi do Wifi-AP) — se os dados pararem
      de chegar aqui, o dataset fica desatualizado sem nenhum erro visível
      neste Pi.
- [ ] `.env` deste projeto tem `BACKUP_PATH` **igual** ao valor confirmado
      acima.

## 2. Hardware

- [ ] RAM disponível (`free -h`) — Label Studio + Postgres embutido pedem
      mais memória do que esse Pi usava só recebendo `rsync`. Se estiver
      apertado, considere `docker compose` com limites de memória ou trocar
      o storage padrão do Label Studio.
- [ ] Espaço em disco (`df -h`) na partição que vai guardar
      `label_studio_data/`, `datasets/` e `drive_downloads/` — datasets de
      imagem crescem rápido.
- [ ] Se possível, esses diretórios ficam em NVMe/SSD (`/mnt/nvme/...`),
      não no cartão SD — mesmo padrão já usado por DrowsyDriving/Wifi-AP.

## 3. Docker / Label Studio

- [ ] `docker` e `docker compose` instalados e funcionando
      (`docker compose version`).
- [ ] `docker compose up -d label-studio` sobe sem erro e
      `http://<pi-backup>:8081` abre no navegador.
- [ ] Login criado, API key gerada em *Account & Settings* e copiada para
      `LABEL_STUDIO_API_KEY` no `.env`.
- [ ] Os dois projetos criados manualmente com os títulos exatos usados em
      `dataset_builder/cli.py::BEHAVIOR_PROJECTS` (`DrowsyDriving - Cinto
      de seguranca`, `DrowsyDriving - Fumo ao volante`) e o *Labeling
      Interface* de cada um (XML no README.md).
- [ ] *Cloud Storage → Local files* configurado em cada projeto apontando
      para `/label-studio/data/backup`, e uma imagem de teste carrega
      corretamente dentro do Label Studio (não só o ícone quebrado).

## 4. rclone / Google Drive

- [ ] `rclone` instalado (`rclone version`).
- [ ] `rclone config` rodado, remote criado com o **mesmo nome** de
      `RCLONE_REMOTE` no `.env` (padrão: `gdrive`).
- [ ] Teste manual: `rclone lsd gdrive:` lista as pastas do Drive sem
      pedir login de novo (token OAuth salvo corretamente).
- [ ] Pasta `AiTraining/` no Drive acessível pela mesma conta Google que
      você vai usar para abrir os notebooks no Colab.

## 5. Python / pipeline

- [ ] `python3 -m venv .venv && source .venv/bin/activate && pip install -r
      requirements.txt` roda sem erro.
- [ ] `pytest` passa localmente antes de rodar contra dados reais.
- [ ] `python -m dataset_builder.cli push seatbelt` roda sem erro contra o
      Label Studio real e cria tarefas visíveis na UI.
- [ ] Depois de revisar pelo menos uma tarefa na UI,
      `python -m dataset_builder.cli export seatbelt` gera
      `datasets/seatbelt/` com `images/`, `labels/` e `data.yaml`.

## 6. drive_sync.sh

- [ ] `./drive_sync.sh push seatbelt` sobe o dataset gerado acima para o
      Drive sem erro.
- [ ] `/var/log/ai_training.log` está sendo escrito (confirma que o script
      tem permissão de escrita nesse caminho, ou ajuste `LOG` no script).
- [ ] `/var/run/drive_sync.lock` some depois que o script termina (não
      trava uma segunda execução para sempre).

## 7. model_promote.py / deploy

- [ ] `DROWSY_REPO_PATH` no `.env` aponta para um checkout local **git**
      do DrowsyDriving, limpo (`git status` sem alterações pendentes).
- [ ] Esse checkout tem acesso de push configurado (chave SSH ou token) —
      mas confirme que **você**, não um processo automático, é quem vai
      rodar `git push` depois do `model_promote.py`.
- [ ] Rodar `python model_promote.py seatbelt --repo-path <...>` uma vez
      com dados de teste (mesmo sem `.onnx` real, só pra validar o fluxo)
      cria a branch esperada e não tenta dar push sozinho.

## 8. Ponta a ponta

- [ ] Um ciclo completo com poucos dados reais (1-2 dias de captura, 5-10
      tarefas revisadas) rodado do passo 1 ao 7 do README.md sem erros
      antes de agendar qualquer execução periódica via `systemd
      timer`/`cron`.
