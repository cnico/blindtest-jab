# Blind Test JAB — animation en temps réel

Application web pour animer un blind test musical : un animateur pilote les manches et le
chrono depuis son navigateur, les joueurs se connectent depuis leur téléphone et appuient
sur un gros bouton buzzer horodaté à la milliseconde **côté serveur** (WebSocket persistant),
et le tableau des scores est mis à jour en continu chez tout le monde.

**Backend Python 3.13** (FastAPI + uvicorn, deps via `uv`), **déployé sous forme de
conteneurs Docker** (app + nginx) sur un VPS OVH. **Aucune base de données** : état en
mémoire + snapshot JSON optionnel (`data/state.json`).

## Spécifications (OpenSpec)

Le projet est entièrement spécifié au format OpenSpec :

- `openspec/project.md` — contexte, pile technique, structure du projet, conventions
- `openspec/specs/<capabilite>/spec.md` — exigences (SHALL) et scénarios (WHEN/THEN) :
  - `protocole-temps-reel` — WebSocket `/ws`, rôles, tokens de reconnexion, horloge serveur, heartbeat
  - `lobby` — nombre de joueurs, connexion par nom, code animateur (`HOST_CODE`)
  - `manche-chrono` — cycle de manche, chrono serveur, métadonnées du morceau
  - `buzzer-ordre` — un buzz par joueur/manche, horodatage serveur ms + seq, ordre complet historisé
  - `scores` — +1 point au gagnant désigné, scoreboard en continu, snapshot `data/state.json`
  - `ihm-animateur` / `ihm-joueur` — les deux pages full page
  - `deploiement-ovh` — déploiement conteneurisé (Dockerfile, docker-compose, nginx, TLS, VPS OVH)

## Structure

```
blindtest-app/
├── pyproject.toml / uv.lock   # deps Python (uv) : fastapi, uvicorn[standard]
├── Dockerfile                 # image python:3.13-slim, non-root, HEALTHCHECK /healthz
├── docker-compose.yml         # services app (interne) + nginx (80/443, TLS, wss)
├── app/                       # backend : main.py (FastAPI + /ws), game.py, protocol.py, snapshot.py
├── public/                    # 100 % statique, aucun build :
│                              #   index.html + player.js/css (joueur), animateur/ + host.js/css (régie),
│                              #   common.js/css + net.js (partagés)
├── data/                      # snapshot JSON optionnel (volume compose, .gitignore)
├── certs/                     # certificats Let's Encrypt (volume nginx, .gitignore)
├── deploy/nginx.conf          # statique + proxy WebSocket vers app:3000
└── openspec/                  # spécifications
```

## Lancer en local (devcontainer Python 3.13 fourni)

```bash
uv sync                                   # installe deps + ruff/pytest
HOST_CODE=1234 uv run uvicorn app.main:app --port 3000 --reload   # redémarre à chaque modif du code
```

- Joueur : http://localhost:3000/ (l'adresse à partager aux joueurs)
- Animateur (régie) : http://localhost:3000/animateur/ (code `1234`)

## Déployer sur un VPS OVH (conteneurs)

Voir `openspec/specs/deploiement-ovh/spec.md` et `docker-compose.yml` :

```bash
docker compose up -d --build              # après avoir renseigné .env (HOST_CODE)
certbot certonly --webroot -w ./public -d blindtest.example.com   # puis docker compose restart nginx
```

nginx publie 80/443, sert `public/` et proxifie `wss://…/ws` vers le conteneur `app`
(port 3000 interne uniquement). Mise à jour : nouvelle image + `docker compose up -d`.
