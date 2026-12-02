# Contexte projet — Blind Test animateur

## Objectif

Application web permettant à un animateur d'animer un blind test musical en temps réel :
les joueurs se connectent depuis leur navigateur (téléphone), appuient sur un bouton
« buzzer » dont l'appui est horodaté à la milliseconde **côté serveur** via WebSocket,
et l'animateur attribue un point au gagnant de chaque manche avec un tableau des scores
affiché en continu chez tous les participants.

## Contraintes

- Déploiement sur **Clever Cloud en application Python managée**.
- Frontend full page 100 % statique, servi sans étape de build par l'app FastAPI elle-même.
- Backend **Python 3.13** (FastAPI + uvicorn), gestion des dépendances via **uv** (`uv.lock`).
- Aucune base de données : état en mémoire dans le processus, snapshot JSON optionnel.
- Temps réel garanti par une connexion WebSocket persistante (`wss://` en production).
- Une seule session de jeu à la fois : un animateur, N joueurs.

## Point d'architecture

Un hébergement purement statique ne peut pas accepter de WebSocket. Le projet tourne donc
comme **un seul processus Python** (FastAPI/uvicorn) qui sert à la fois la full page statique
`public/`, le WebSocket `/ws` et `/healthz`. Sur Clever Cloud (application Python managée,
mode uv), il écoute sur `0.0.0.0:8080` derrière le proxy de Clever Cloud, qui fournit HTTPS et
`wss://`. Une **seule instance** : l'état de la partie est en mémoire. Aucune base de données.

## Pile retenue

- Backend : Python >= 3.13, FastAPI + `uvicorn[standard]` (WebSocket natif), `segno` (QR code SVG), dépendances
  verrouillées via `uv` (`pyproject.toml` + `uv.lock`). Aucune BDD.
- Frontend : HTML + CSS + modules ES vanilla, zéro dépendance, zéro build.
- Dev : devcontainer Python 3.13 fourni (`.devcontainer`), `ruff` (lint/format), `pytest`.
- Infra : Clever Cloud, application Python managée (uv), instance unique, FS Bucket optionnel.

## Environnement de développement

Le devcontainer fourni (`.devcontainer/devcontainer.json`, image
`mcr.microsoft.com/devcontainers/python:3.13-trixie`) correspond à la pile retenue :
Python 3.13, venv via uv (`UV_PYTHON_PREFERENCE=only-system`), extensions Ruff.
Commandes usuelles : `uv sync` (installe deps + dev), `uv run uvicorn app.main:app --port 3000`,
`uv run ruff check .`, `uv run pytest`.

## Structure cible du projet

```
blindtest-app/
├── pyproject.toml                # deps : fastapi, uvicorn[standard], segno ; groupes dev : ruff, pytest
├── uv.lock                       # lock reproductible (uv lock)
├── app/                          # backend Python
│   ├── __init__.py
│   ├── main.py                   # FastAPI : statique public/ + route WebSocket /ws + /healthz
│   ├── game.py                   # machine à états des phases : idle -> active -> ended -> (idle | active)
│   ├── protocol.py               # modèles/validation des messages JSON (pydantic)
│   └── snapshot.py               # persistance optionnelle data/state.json (sans BDD)
├── public/                       # 100 % statique, aucun build (servi par l'app)
│   ├── index.html                # page joueur (racine /) : inscription + buzzer plein écran
│   ├── player.js / player.css    # logique et style joueur (mobile d'abord)
│   ├── animateur/index.html      # page régie animateur (/animateur/), protégée par HOST_CODE
│   ├── host.js / host.css        # logique et style régie (tableau de bord desktop/tablette)
│   ├── common.js / common.css    # partagés : formats, reconnexion, état de jeu, chrono
│   ├── net.js                    # wrapper WebSocket + estimation d'offset d'horloge serveur
│   ├── logo-jab.png              # logo JAB 256 px (disque, fond transparent), dérivé de JAB_logo_r1.jpg
│   ├── favicon.ico / favicon-32.png / apple-touch-icon.png   # icônes dérivées du logo
│   └── JAB_logo_r1.jpg           # logo source (non référencé par les pages)
├── data/                         # snapshot JSON optionnel (FS Bucket sur Clever Cloud, .gitignore)
├── openspec/                     # spécifications (ce dossier)
│   ├── project.md
│   └── specs/<capabilite>/spec.md
└── README.md
```

## Conventions

- Spécifications au format OpenSpec : `openspec/specs/<capabilite>/spec.md`, exigences en
  SHALL/MUST, scénarios en `#### Scenario:` avec puces `**WHEN**` / `**THEN**` / `**AND**`.
- Les en-têtes OpenSpec (`Purpose`, `Requirement`, `Scenario`) restent en anglais pour la
  compatibilité avec l'outillage ; le contenu est en français.
- Toute évolution future passe par une change proposal dans `openspec/changes/<id>/`.
- Protocole : messages JSON texte sur WebSocket, champ `type` obligatoire.
- Horodatage : toujours généré côté serveur (`time.time()` en ms) à la réception du message,
  jamais côté client (le client ne sert qu'à afficher le chrono via offset ping/pong).
- UI en français. Une manche = un morceau ; l'audio est lu hors application (poste de
  l'animateur / salle), l'application ne transporte pas le son.
- Lint/format : `ruff` (line-length 100, target py313) ; tests : `pytest`.
