# Pause de manche

## Why

Quand un joueur buzze, l'animateur veut figer le jeu le temps d'écouter sa réponse : bloquer
les autres joueurs et arrêter le chrono, puis reprendre si la réponse est fausse.

## What Changes

- Nouvelle phase `paused` et messages animateur `pauseRound` / `resumeRound` (code d'erreur
  `not_paused`).
- Pause : chrono figé (`pausedAt`), buzz ignorés, joueurs affichés « En pause ».
- Reprise (annuler la pause) : `startedAt` décalé de la durée de la pause, le chrono reprend là
  où il s'était arrêté ; les joueurs n'ayant pas encore buzzé peuvent buzzer.
- Depuis la pause : `award` termine la manche (à `pausedAt`) puis attribue le point ;
  `resetRound` passe la manche ; `endRound` la termine.
- Régie : boutons Pause / Reprendre, raccourci P, chrono figé mis en évidence.
- Joueur : buzzer ambre « PAUSE ».

## Impact

- Specs modifiées : `manche-chrono`, `protocole-temps-reel`, `ihm-animateur`, `ihm-joueur`.
