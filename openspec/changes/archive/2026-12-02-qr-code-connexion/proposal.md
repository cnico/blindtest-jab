# QR code de connexion joueur

## Why

Pour faire entrer les joueurs rapidement, l'animateur doit pouvoir leur montrer un QR code de
l'adresse de la partie plutôt que de la dicter. Le champ « Joueurs attendus » était aussi
inutilement large.

## What Changes

- Réglages de la partie : champ « Joueurs attendus » réduit (~6 caractères).
- Texte « Lien connexion joueur », lien vers l'URL de la partie (page joueur), avec en face une
  miniature du QR code de cette URL ; un clic sur la miniature l'agrandit dans une modale.
- Backend : `GET /qr.svg?url=…` génère le QR code en SVG (nouvelle dépendance `segno`,
  Python pur). L'URL vient de la régie (son `location`), donc c'est l'adresse publique réelle,
  y compris derrière le proxy HTTPS de Clever Cloud.

## Impact

- Specs : `ihm-animateur` ; `project.md` (pile).
- Code : `pyproject.toml`, `uv.lock`, `app/main.py`, `public/animateur/index.html`,
  `public/host.js`, `public/host.css`, `tests/test_app.py`.
