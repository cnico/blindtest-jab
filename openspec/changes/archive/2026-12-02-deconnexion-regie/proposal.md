# Déconnexion de la régie (bouton et inactivité)

## Why

Une régie restée ouverte (oubliée sur un téléphone ou un ordinateur) bloque l'accès des autres
animateurs (`host_taken`). L'animateur doit pouvoir la libérer, et elle doit se libérer seule
après une longue inactivité.

## What Changes

- Protocole : nouveau message animateur `{type:"logout"}` ; le serveur retire le rôle host à la
  connexion (qui reste ouverte) et répond `{type:"loggedOut"}`.
- Régie : bouton « Déconnecter » dans l'en-tête (icône seule sur smartphone).
- Régie : inactivité suivie côté page ; fenêtre d'avertissement avec compte à rebours au bout
  de 10 min, déconnexion automatique au bout de 15 min.
- Après déconnexion : code oublié, écran de connexion avec message, mise en veille de l'écran
  de nouveau autorisée. La partie n'est pas modifiée.

## Impact

- Specs : `ihm-animateur`, `lobby` (un seul animateur), `protocole-temps-reel` (types host-only).
- Code : `app/protocol.py`, `app/main.py`, `public/host.js`, `public/common.js`,
  `public/animateur/index.html`, `public/host.css`, `tests/test_app.py`.
