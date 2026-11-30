# Déploiement conteneurisé (OVH) — Specification

## Purpose

Définir la structure du projet et le déploiement sous forme de conteneurs Docker sur un
serveur simple de type VPS OVH : un conteneur applicatif Python (FastAPI/uvicorn, WebSocket)
+ un conteneur nginx (TLS + statique), sans aucune base de données.

## Requirements

### Requirement: Structure du projet

The repository SHALL follow the layout defined in `openspec/project.md` :
`pyproject.toml` + `uv.lock` (uv), `Dockerfile`, `docker-compose.yml`, `app/` (backend
Python), `public/` (statique, sans build), `deploy/nginx.conf`, `data/` (snapshot,
gitignored), `certs/` (certificats, gitignored), `openspec/` (spécifications).

### Requirement: Image conteneur applicatif unique

The system SHALL ship a multi-stage `Dockerfile` based on `python:3.13-slim` with
dependencies installed by `uv` from the frozen lock (`uv sync --frozen --no-dev`), running
as a **non-root** user, exposing port 3000, with a `HEALTHCHECK` on `GET /healthz`, and
started with `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-3000}` (shell form, so `PORT` is honoured).

#### Scenario: Build reproductible

- **WHEN** `docker build -t blindtest-app:latest .` runs with the committed `uv.lock`
- **THEN** the image installs exactly the locked dependency set and starts uvicorn on port 3000

### Requirement: Backend Python FastAPI/uvicorn

The system SHALL implement the backend in Python 3.13 with FastAPI + uvicorn : WebSocket
endpoint `/ws`, health endpoint `GET /healthz` (200 si le service est vivant), and in local
development only, serving of `public/` static files. Configuration via environment
variables `PORT` (default 3000) and `HOST_CODE`.

### Requirement: docker compose à deux services

The system SHALL provide `docker-compose.yml` with:
- `app` : built from the `Dockerfile`, `restart: unless-stopped`, `env_file: .env`, port
  3000 **exposé en interne uniquement** (`expose`, jamais publié sur l'hôte), volume
  `./data:/app/data` for the JSON snapshot, healthcheck;
- `nginx` : image `nginx:alpine`, ports `80:80` and `443:443` publiés, volumes for
  `deploy/nginx.conf`, `./public` (statique) and `./certs/letsencrypt` (TLS, read-only),
  `depends_on: app (service_healthy)`.

#### Scenario: Démarrage

- **WHEN** `docker compose up -d --build` runs on the VPS with a valid `.env`
- **THEN** both containers start, nginx waits for the app healthcheck, and the site answers on 443

### Requirement: nginx sert la statique et proxifie le WebSocket

The nginx container SHALL serve `public/` directly (full page statique, `try_files ... /index.html`)
and proxy only `/ws` to `app:3000` with WebSocket support: `proxy_http_version 1.1`,
`proxy_set_header Upgrade $http_upgrade`, `proxy_set_header Connection "upgrade"`, long
`proxy_read_timeout`/`proxy_send_timeout` (>= 1 h), so clients use `wss://<domaine>/ws`.
Config: `deploy/nginx.conf`. Static files SHALL be served with `Cache-Control: no-cache` (also by the app in
development) so browsers revalidate them and always load the current version of the pages.

#### Scenario: WebSocket à travers nginx

- **WHEN** a browser connects to `wss://blindtest.example.com/ws`
- **THEN** nginx forwards the upgrade to the app container and the connection stays open
  for hours without being cut by a proxy timeout

### Requirement: TLS Let's Encrypt

The system SHALL use Let's Encrypt certificates renewed with `certbot --webroot`
(webroot = `./public`, the ACME challenge being served by the nginx container on port 80),
stored in `./certs/letsencrypt` (`certbot --config-dir ./certs/letsencrypt`) and mounted
read-only into the nginx container. The first certificate is obtained with `--standalone`
(see deployment procedure). Renewal: `certbot renew --config-dir ./certs/letsencrypt
--webroot -w ./public` puis `docker compose restart nginx`.

### Requirement: Aucune base de données

The system SHALL NOT require any database container or service. State lives in the app
process memory; the optional `data/state.json` snapshot is a plain file on a compose volume.

#### Scenario: Redémarrage du conteneur app

- **WHEN** the `app` container restarts (deploy, crash, reboot du VPS) with a valid `data/state.json`
- **THEN** players (tokens), scores and round number are restored; buzz lists are not

### Requirement: Procédure de déploiement sur un VPS OVH

Deployment SHALL follow these steps on a fresh Debian 12 VPS OVH:
1. install Docker Engine + compose plugin and `ufw`; `ufw allow OpenSSH`,
   `ufw allow 80,443/tcp`, then `ufw enable` (SSH autorisé **avant** d'activer ufw)
2. clone the repo into `/opt/blindtest`; `cp .env.example .env` and set `HOST_CODE`;
   create `data/` writable by the container's non-root user
3. build the image (`docker build`) or pull it from a registry (OVH Public Cloud Registry,
   GHCR, Docker Hub) referenced by `image:` in `docker-compose.yml`
4. obtain the first certificate before nginx runs (nginx cannot start its 443 server
   without it): `certbot certonly --standalone --config-dir /opt/blindtest/certs/letsencrypt
   -d <domaine>`, then `docker compose up -d` (all services)
5. logs: `docker compose logs -f app`; updates: `git pull` (statique `public/` servie
   directement par nginx) + pull or build the new image + `docker compose up -d`

#### Scenario: Mise à jour en production

- **WHEN** the maintainer pulls the new image and runs `docker compose up -d` on the VPS
- **THEN** only the `app` container is recreated, nginx keeps running, and scores are
  restored from the `./data` volume

### Requirement: Ports et pare-feu

The system SHALL expose only ports 80 and 443 (plus SSH for administration) on the host
(ufw); port 3000 of the app
SHALL remain internal to the compose network and unreachable from outside.

### Requirement: Portabilité vers une plateforme conteneur OVH

The image SHALL be portable to OVH Public Cloud container platforms (Managed Kubernetes
Service, App Engine): same image, configuration via `PORT`/`HOST_CODE` env vars, TLS
terminated by the platform ingress (wss supporté), volume `data` remplacé par un stockage
objet ou un PVC selon la plateforme. The VPS + compose deployment remains the reference.
