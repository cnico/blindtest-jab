# Remise à zéro des scores : retour à la manche 1

## Why

Après « Remettre les scores à zéro », le compteur de manches continuait (manche 7, 8…), ce qui
ne correspond pas à un nouveau départ.

## What Changes

- `resetScores` remet aussi le compteur de manches à 0 (la prochaine manche est la 1) et annule
  la manche en cours éventuelle (phase `idle`, buzz, KO et gagnant effacés).
- Diffusion : `round` (idle, round 0), `buzzes` vide, `scoreboard`, `lobby`.
- Régie : texte de la fenêtre de confirmation mis à jour.
- Les joueurs restent inscrits et connectés (contrairement à « Nouvelle partie »).

## Impact

- Spec modifiée : `scores`.
