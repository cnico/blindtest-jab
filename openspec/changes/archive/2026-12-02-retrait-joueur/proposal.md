# Retrait d'un joueur par l'animateur

## Why

Quand la partie est complète, un joueur parti (ou inscrit par erreur) bloque une place.
L'animateur doit pouvoir le retirer pour laisser entrer quelqu'un d'autre.

## What Changes

- Protocole : message animateur `{type:"removePlayer", playerId}` ; diffusion de
  `{type:"playerRemoved", playerId, name}` puis `buzzes`, `lobby`, `scoreboard` ; nouveau code
  d'erreur `removed` pour la reconnexion avec le token d'un joueur retiré.
- Jeu : le joueur, son score, son buzz et son KO de la manche en cours sont supprimés ; le
  nombre attendu ne change pas, une place se libère.
- Régie : bouton « ✕ » sur chaque ligne du tableau des joueurs, avec confirmation dans la
  fenêtre modale (comme « Nouvelle partie »).
- Page joueur : le joueur retiré revient au formulaire avec un message et peut rejoindre de
  nouveau s'il reste une place.

## Impact

- Specs : `lobby`, `protocole-temps-reel`, `ihm-animateur`, `ihm-joueur`.
- Code : `app/game.py`, `app/protocol.py`, `app/main.py`, `public/common.js`,
  `public/player.js`, `public/host.js`, `public/host.css`, `public/animateur/index.html`,
  `tests/test_app.py`.
