# Limiter le nombre de joueurs au nombre attendu

## Why

Le nombre de joueurs attendus réglé par l'animateur était purement indicatif : n'importe qui
pouvait rejoindre au-delà. L'animateur veut maîtriser le nombre de places.

## What Changes

- Serveur (`game.py`) : un nouveau joueur est refusé (`error/lobby_full`) quand le nombre de
  joueurs inscrits (en ligne ou non) atteint `expected` ; la reconnexion par token reste
  toujours acceptée ; `expected = 0` signifie « pas de limite ».
- Serveur : `setExpectedPlayers` refuse (`error/below_players`) une valeur inférieure au nombre
  d'inscrits. La hausse reste toujours possible, y compris en cours de partie ; une fois la
  partie complète, plus aucune baisse n'est possible.
- Régie : badge « complet », bandeau explicatif, minimum du champ = nombre d'inscrits.
- Joueur : message « partie complète » sur le formulaire d'inscription.

## Impact

- Specs modifiées : `lobby`, `protocole-temps-reel` (nouveaux codes d'erreur), `ihm-animateur`,
  `ihm-joueur`.
