# Annonce du gagnant du point à tous les joueurs

## Why

Quand l'animateur attribue le point, seul le gagnant le voyait (flash « +1 point ! ») ; les
autres joueurs ne savaient pas qui avait trouvé.

## What Changes

- Serveur : nouveau message diffusé à tous `{type:"pointAwarded", round, playerId, name}` à
  chaque attribution ; le gagnant de la manche (`winner`) est ajouté à l'état envoyé dans
  `welcome` et remis à `null` à la manche suivante ou quand la manche est passée.
- Joueur : annonce plein écran (« +1 point ! » pour le gagnant, « Point pour <nom> » pour les
  autres), puis ligne d'état conservée jusqu'à la manche suivante, y compris après reconnexion.
- Régie : le gagnant est repris de `pointAwarded` / `winner` (fiable après rechargement).

## Impact

- Specs modifiées : `scores`, `ihm-joueur`.
