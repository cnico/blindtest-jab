# Correction manuelle du score (+1 / −1)

## Why

L'animateur doit pouvoir, exceptionnellement et à tout moment, ajouter ou retirer un point à un
joueur (erreur d'attribution, bonus, pénalité).

## What Changes

- Nouveau message animateur `{type:"adjustScore", playerId, delta: 1 | -1}`, accepté quelle que
  soit la phase ; diffusion du `scoreboard` et du `lobby`. Le score ne descend jamais sous 0
  (`error/score_min`). La manche en cours n'est pas modifiée.
- Régie : boutons discrets « −1 » et « +1 » sur chaque ligne du tableau des joueurs ; « −1 »
  désactivé à 0 point.

## Impact

- Specs modifiées : `scores`, `protocole-temps-reel`, `ihm-animateur`.

## Correctifs

- Le tableau se retriait à chaque correction : après un « −1 », les lignes changeaient de place
  et un second clic au même endroit visait un autre joueur. L'ordre des lignes est désormais
  figé pendant les corrections (rang et points mis à jour en direct), puis retrié 2,5 s après
  la dernière correction ou quand la souris quitte le tableau.
- Les joueurs arrivés après la dernière mise à jour des scores n'apparaissaient pas dans le
  tableau de la régie : le tableau fusionne maintenant le lobby avec le classement.
