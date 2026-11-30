# Ergonomie smartphone

## Why

L'animateur pilote souvent la partie depuis son téléphone. Sur un écran de 360 à 390 px, la
régie n'était pas pratique : nom des joueurs masqué par les boutons +1 / KO en pause, action
principale en haut de page (liste des buzz hors écran), en-tête sur deux lignes, cibles
tactiles trop petites (−1 / +1 à 38×31 px).

## What Changes

- Régie < 700 px : en-tête sur une ligne (titre masqué < 420 px, pastille de connexion seule),
  actions de manche dans une barre fixe en bas d'écran, lignes de buzz sur deux lignes (nom
  visible, gros boutons « +1 point » / « KO »), noms longs tronqués, réglages en pleine largeur.
- Écrans tactiles : toutes les cibles ≥ 44 px.
- Consignes plus courtes ; raccourcis clavier mentionnés seulement sur un appareil avec souris.
- Joueur et régie : écran maintenu allumé pendant la partie (Screen Wake Lock).
- Typographie : espaces insécables avant « ? » et « ! ».

## Impact

- Specs modifiées : `ihm-animateur`, `ihm-joueur`. Aucun changement serveur.
