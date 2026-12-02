# Saisie du nombre de joueurs attendus sur smartphone

## Why

Sur smartphone, le champ numérique avec bouton « Définir » était peu pratique : petite cible,
clavier qui s'ouvre, flèches absentes, deux gestes pour valider.

## What Changes

- Le champ + « Définir » est remplacé par un sélecteur « − » [nombre] « + » à grosses cibles,
  appliqué à chaque appui.
- « − » désactivé au nombre d'inscrits (minimum 1), « + » à 64.
- Le nombre reste saisissable (clavier numérique, police ≥ 16 px contre le zoom iOS), appliqué
  à la validation ou en quittant le champ ; valeur refusée = toast et retour à la valeur actuelle.

## Impact

- Spec : `ihm-animateur`.
- Code : `public/animateur/index.html`, `public/host.js`, `public/host.css`.
