# Rang du joueur au classement

## Why

Les joueurs voyaient leur score mais pas leur place au classement.

## What Changes

- Page joueur : à côté du score, rang « 1er », « 2nd », « 3ème »… ; en cas d'égalité,
  « ex-aequo (N joueurs) ». Rang = 1 + nombre de joueurs ayant strictement plus de points.
- Aucun classement affiché tant qu'aucun point n'a été attribué (début de partie, après une
  remise à zéro des scores).
- Code commun : `allScores` (classement complété avec les joueurs arrivés depuis le dernier
  scoreboard, réutilisé par la régie), `standing`, `standingLabel`.
- Aucun changement serveur.

## Impact

- Spec modifiée : `ihm-joueur`.
