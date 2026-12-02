# Déploiement Clever Cloud (application Python managée) — Specification

## Purpose

Héberger l'application sur Clever Cloud en mode application Python managée, seul mode de
déploiement du projet : l'app FastAPI sert les pages statiques et le WebSocket, Clever Cloud
fournit HTTPS.

## Requirements

### Requirement: Build uv

The repository SHALL contain `pyproject.toml` and an up-to-date `uv.lock` at its root, so that
Clever Cloud runs in uv mode (`uv sync --locked --no-progress --no-dev`). The lock file SHALL
be kept in sync with `pyproject.toml` (`uv lock --check` passes), otherwise the build fails.
Runtime dependencies SHALL not rely on dev dependencies.

### Requirement: Démarrage et port

The application SHALL be started by `CC_PYTHON_UV_RUN_COMMAND` set to
`uv run --no-dev uvicorn app.main:app --host 0.0.0.0 --port 8080 --ws-ping-interval 15 --ws-ping-timeout 30`
(the command runs without a shell, so the port is written literally), with
`CC_PYTHON_VERSION=3.13`. The app serves `public/` itself (with `Cache-Control: no-cache`) and
`/ws`; clients use `wss://` automatically when the page is served over HTTPS.

### Requirement: Health check

`CC_HEALTH_CHECK_PATH` SHALL be set to `/healthz`, which answers `200 {"status":"ok"}`; a
deployment is only switched to when it responds.

### Requirement: Code animateur obligatoire

`HOST_CODE` SHALL be set as an environment variable of the Clever Cloud application; without
it the host page would be open to anyone.

### Requirement: Instance unique

Because the whole game state lives in the process memory, the application SHALL run on
exactly one instance, without horizontal autoscaling (`clever scale --instances 1`).
Deployments SHALL preferably happen between games: players are disconnected during the switch
of instance and reconnect automatically.

### Requirement: Persistance optionnelle

The instance disk is ephemeral. To keep players and scores across deployments/restarts, an FS
Bucket add-on MAY be mounted on `/data` (`CC_FS_BUCKET="/data:<BUCKET_HOST>"`), where the
snapshot `data/state.json` is written. `data/` SHALL stay out of the repository.

#### Scenario: Redéploiement avec FS Bucket

- **WHEN** the FS Bucket is mounted on `/data` and the application is redeployed between two games
- **THEN** the new instance reloads players (tokens) and scores from `data/state.json`
