# Séparer l'IHM joueur de l'IHM animateur

## Why

Retour de test : une page unique avec un écran d'accueil « Animateur / Joueur » et un même
style en colonne étroite pour les deux rôles. Les joueurs voyaient l'entrée animateur, et la
régie n'était pas adaptée à un pilotage confortable (tous les boutons visibles quelle que soit
la phase, lobby et scores en double).

## What Changes

- Page joueur à la racine `/` (`index.html`, `player.js`, `player.css`) : mobile d'abord,
  buzzer rond plein écran, couleurs selon l'état, rang du buzz, flash « +1 point ! ».
- Page régie à `/animateur/` (`animateur/index.html`, `host.js`, `host.css`) : tableau de bord
  deux colonnes, contrôles contextuels par phase, raccourci Espace, URL à partager aux joueurs,
  tableau joueurs/scores unique, réglages et actions destructrices regroupés.
- Code partagé extrait dans `common.js` / `common.css` ; `app.js` et `style.css` supprimés.
- `/#/animateur` redirige vers `/animateur/`.
- Aucun changement de protocole ni de backend.

## Impact

- Specs modifiées : `ihm-joueur`, `ihm-animateur`.
- URL à communiquer : joueurs → `/`, animateur → `/animateur/`.
