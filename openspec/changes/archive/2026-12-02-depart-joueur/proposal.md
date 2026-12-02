# Départ volontaire d'un joueur

## Why

Un joueur doit pouvoir quitter la partie proprement, et une autre personne (ou lui-même sur un
autre appareil) doit pouvoir reprendre son nom et son score.

## What Changes

- Page joueur : bouton « Quitter la partie » avec confirmation ; retour au formulaire, nom
  pré-rempli.
- Protocole : message joueur `{type:"leave"}`, réponse `{type:"leftGame"}` ; champ `left` dans
  le lobby.
- Jeu : le joueur parti garde sa place et son score, son token est invalidé, son nom devient
  réutilisable ; une inscription avec ce nom reprend le joueur (même id et score), même si la
  partie est complète. Un joueur simplement hors ligne garde son nom bloqué (`name_taken`).
- Régie : étiquette « parti » dans le tableau des joueurs.

## Impact

- Specs : `lobby`, `protocole-temps-reel`, `ihm-joueur`, `ihm-animateur`.
- Code : `app/game.py`, `app/protocol.py`, `app/main.py`, `public/index.html`,
  `public/player.js`, `public/player.css`, `public/host.js`, `public/host.css`,
  `tests/test_app.py`.
