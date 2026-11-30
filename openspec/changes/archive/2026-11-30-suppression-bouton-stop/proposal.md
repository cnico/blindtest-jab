# Suppression du bouton « Stop — terminer la manche »

## Why

Avec la pause, le KO et l'attribution du point depuis la pause, le bouton « Stop » ne sert
plus : l'animateur clôt toujours une manche depuis la pause (point attribué ou manche passée).

## What Changes

- Régie : bouton « ■ Stop — terminer la manche » supprimé ; pendant une manche, seul « ⏸ Pause »
  est proposé.
- Raccourci Espace : lance la manche, la met en pause ou la reprend (il terminait la manche).
- Serveur et protocole inchangés : `endRound` reste accepté (compatibilité, tests).

## Impact

- Spec modifiée : `ihm-animateur`.
