# KO : mauvaise réponse pendant la pause

## Why

Pendant la pause, l'animateur écoute les réponses des joueurs qui ont buzzé. Il doit pouvoir
écarter ceux qui se trompent jusqu'à la fin de la manche, tout en laissant les autres rejouer.

## What Changes

- Nouveau message animateur `{type:"markKo", playerId}` (uniquement en pause, pour un joueur
  ayant buzzé) ; diffusion `{type:"ko", round, playerId, name}` ; liste `ko` dans l'état.
- Un joueur KO ne peut plus buzzer ni recevoir le point (`player_ko`) jusqu'à la fin de la manche.
- À la reprise de la pause, la liste des buzz est effacée : les joueurs non KO peuvent rebuzzer.
- Régie : boutons « +1 point » et « ✗ KO » sur chaque ligne de l'ordre des buzz pendant la
  pause, lignes KO barrées, rappel des KO après la reprise.
- Joueur KO : dès le clic de l'animateur (pendant la pause), buzzer rouge « KO » et message
  « Mauvaise réponse, vous rejouerez à la prochaine manche », jusqu'à la fin de la manche.
- Nouveaux codes d'erreur : `already_ko`, `player_ko`.

## Impact

- Specs modifiées : `buzzer-ordre`, `manche-chrono`, `protocole-temps-reel`, `ihm-animateur`,
  `ihm-joueur`.
