# Suppression du déploiement Docker / OVH

## Why

Le déploiement se fait uniquement sur Clever Cloud en application Python managée. Les
fichiers du déploiement conteneurisé (Docker, docker compose, nginx, TLS Let's Encrypt sur VPS
OVH) ne servent plus et brouillent la documentation.

## What Changes

- Suppression de `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `deploy/nginx.conf`,
  `.env.example` (utilisé seulement par docker compose) et de la capabilité `deploiement-ovh`.
- `.gitignore` : retrait de `certs/`.
- README, `openspec/project.md`, commentaires de `app/main.py` et spec
  `deploiement-clevercloud` : Clever Cloud devient l'unique mode de déploiement ; l'app sert
  toujours elle-même `public/`.
- Le devcontainer (`.devcontainer/`) est conservé : il sert à l'environnement de
  développement, pas au déploiement.

## Impact

- Specs : `deploiement-ovh` supprimée, `deploiement-clevercloud` mise à jour.
- Aucun changement de comportement de l'application.
