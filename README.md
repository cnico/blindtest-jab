# Blind Test JAB — animation en temps réel

Application web pour animer un blind test musical : un animateur pilote les manches et le
chrono depuis son navigateur, les joueurs se connectent depuis leur téléphone et appuient
sur un gros bouton buzzer horodaté à la milliseconde **côté serveur** (WebSocket persistant),
et le tableau des scores est mis à jour en continu chez tout le monde.

**Backend Python 3.13** (FastAPI + uvicorn, deps via `uv`), déployable **sur Clever Cloud en
application Python managée** ou **sous forme de conteneurs Docker** (app + nginx) sur un VPS.
**Aucune base de données** : état en mémoire + snapshot JSON optionnel (`data/state.json`).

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
  - `deploiement-clevercloud` — application Python managée Clever Cloud (uv, port 8080, instance unique)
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

## Déployer sur Clever Cloud (application Python managée)

Clever Cloud détecte `uv.lock` et installe les dépendances avec
`uv sync --locked --no-dev` (pas de `requirements.txt`, pas de Docker ni de nginx). L'app
FastAPI sert elle-même les pages de `public/` et le WebSocket `/ws` ; HTTPS et `wss://` sont
fournis par Clever Cloud. Les fichiers `Dockerfile`, `docker-compose.yml` et `deploy/` ne
servent pas dans ce mode.

### Variables d'environnement

| Variable | Valeur | Rôle |
|---|---|---|
| `CC_PYTHON_VERSION` | `3.13` | Version de Python |
| `CC_PYTHON_UV_RUN_COMMAND` | `uv run --no-dev uvicorn app.main:app --host 0.0.0.0 --port 8080 --ws-ping-interval 15 --ws-ping-timeout 30` | Démarrage. Lancée **sans shell** : pas de `$PORT`, le port **8080** est écrit en dur |
| `CC_HEALTH_CHECK_PATH` | `/healthz` | Le déploiement n'est validé que si cette URL répond 2xx |
| `HOST_CODE` | *(ton code secret)* | Code d'accès de la régie. **Obligatoire** : sans lui, la régie est ouverte à tous |
| `CC_FS_BUCKET` | `/data:<BUCKET_HOST>` | *Optionnel*, voir « Persistance » ci-dessous |

### Première mise en place (CLI `clever-tools`)

```bash
clever login
clever create --type python blindtest-jab        # depuis la racine du dépôt git
clever env set CC_PYTHON_VERSION 3.13
clever env set CC_PYTHON_UV_RUN_COMMAND "uv run --no-dev uvicorn app.main:app --host 0.0.0.0 --port 8080 --ws-ping-interval 15 --ws-ping-timeout 30"
clever env set CC_HEALTH_CHECK_PATH /healthz
clever env set HOST_CODE 'ton-code-secret'
clever scale --instances 1                       # UNE seule instance, voir ci-dessous
clever deploy                                    # déploie le dernier commit
clever open                                      # ouvre l'app ; logs : clever logs
```

`clever deploy` pousse le **dernier commit** de la branche courante : commite tes
changements avant de déployer (équivalent git : `git push clever HEAD:master`). Nom de domaine
personnalisé : `clever domain add blindtest.mon-club.fr`, puis le CNAME indiqué par Clever Cloud.

- Joueurs : `https://<ton-domaine>/`
- Régie : `https://<ton-domaine>/animateur/`

### Points d'attention

- **Une seule instance, sans autoscaling.** Tout l'état de la partie (joueurs, manche, buzz)
  est en mémoire dans le processus : avec 2 instances, les joueurs seraient répartis entre deux
  parties différentes. Garde une taille fixe d'**1 instance** (`clever scale --instances 1`,
  ou menu *Scalability* de la console, minimum = maximum = 1).
- **Déployer entre deux parties.** Pendant un déploiement, Clever Cloud démarre la nouvelle
  instance puis arrête l'ancienne : les joueurs sont déconnectés et se reconnectent
  automatiquement sur la nouvelle. Sans persistance (ci-dessous), la partie en cours est perdue.
- **Persistance (optionnelle).** Le disque d'une instance est effacé à chaque déploiement ou
  redémarrage, donc `data/state.json` aussi. Pour conserver joueurs et scores, crée un add-on
  **FS Bucket** (console Clever Cloud), lie-le à l'application, puis :
  `clever env set CC_FS_BUCKET "/data:<BUCKET_HOST>"` (valeur `BUCKET_HOST` fournie par
  l'add-on) et `clever restart`. Le dossier `data/` doit rester absent du dépôt (il est dans
  `.gitignore`). La manche en cours n'est jamais restaurée, seulement joueurs et scores.
- **Taille d'instance** : la plus petite suffit (un processus asynchrone, quelques dizaines de
  joueurs).

## Déployer sur un VPS OVH (conteneurs)

Voir `openspec/specs/deploiement-ovh/spec.md` et `docker-compose.yml` :

```bash
docker compose up -d --build              # après avoir renseigné .env (HOST_CODE)
certbot certonly --webroot -w ./public -d blindtest.example.com   # puis docker compose restart nginx
```

nginx publie 80/443, sert `public/` et proxifie `wss://…/ws` vers le conteneur `app`
(port 3000 interne uniquement). Mise à jour : nouvelle image + `docker compose up -d`.
