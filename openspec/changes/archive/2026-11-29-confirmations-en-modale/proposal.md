# Confirmations des actions destructrices en fenêtre modale

## Why

La confirmation de « Nouvelle partie » et « Remettre les scores à zéro » s'affichait en ligne
dans la carte Réglages, peu visible et sans bloquer le reste de la régie.

## What Changes

- Régie : la confirmation devient une fenêtre modale (`<dialog>` + `showModal()`) avec titre,
  explication des conséquences, bouton de confirmation nommé selon l'action, « Annuler » ayant
  le focus par défaut et décompte avant annulation automatique (10 s).
- Fermeture sans effet par « Annuler », Échap, clic sur le fond ou délai écoulé.
- Le raccourci Espace (lancer / terminer la manche) est inactif tant que la modale est ouverte.
- Pas de changement serveur ni de protocole.

## Impact

- Spec modifiée : `ihm-animateur`.
