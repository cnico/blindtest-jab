# Solder la manche avant de lancer la suivante

## Why

Depuis une manche terminée, l'animateur pouvait lancer la suivante sans avoir attribué le
point ni passé la manche, et ainsi oublier un point.

## What Changes

- Serveur : `startRound` depuis `ended` est refusé (`error/round_not_closed`) tant qu'aucun
  point n'a été attribué ; « Passer » (`resetRound`) ramène en `idle` et débloque.
- Régie : bouton « Lancer la manche N » et raccourci Espace désactivés dans ce cas, consigne
  explicite et bouton « Passer sans attribuer de point » à côté.

## Impact

- Specs modifiées : `manche-chrono`, `protocole-temps-reel` (nouveau code), `ihm-animateur`.
