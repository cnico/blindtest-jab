# Déploiement Clever Cloud (application Python managée)

## Why

L'hébergement prévu est Clever Cloud en application Python managée, en plus (ou à la place)
du déploiement Docker sur VPS.

## What Changes

- Vérification : le projet est compatible tel quel avec le mode uv de Clever Cloud
  (`uv.lock` à jour, build `uv sync --locked --no-dev` en Python 3.13 sans dépendances de dev,
  démarrage uvicorn sur `0.0.0.0:8080`, `/healthz`, pages et WebSocket servis par l'app).
- README : section Clever Cloud (variables `CC_PYTHON_VERSION`, `CC_PYTHON_UV_RUN_COMMAND`,
  `CC_HEALTH_CHECK_PATH`, `HOST_CODE`, `CC_FS_BUCKET` optionnel ; commandes `clever` ; points
  d'attention : instance unique, déploiement entre deux parties, disque éphémère).
- `.env.example` : commentaire mis à jour (Docker uniquement, URL `/animateur/`).
- Nouvelle spec `deploiement-clevercloud`. Aucun changement de code applicatif.

## Impact

- Nouvelle spec : `deploiement-clevercloud`.
