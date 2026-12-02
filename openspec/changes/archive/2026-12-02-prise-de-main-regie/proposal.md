# Prise de main forcée de la régie

## Why

Si l'animateur perd le contrôle de l'appareil qui tient la régie (téléphone perdu, à plat,
navigateur planté…), personne ne peut rouvrir la régie : `host_taken` tant que la connexion
reste ouverte. Il faut pouvoir reprendre la main depuis un autre appareil.

## What Changes

- Bouton « Prendre la main » sur l'écran de connexion de la régie quand elle est déjà ouverte
  ailleurs, avec confirmation en fenêtre modale ; protégé par le code animateur.
- Protocole : `hello` animateur accepte `force` et `session` ; `welcome` renvoie une `session` ;
  l'ancienne régie reçoit `hostReplaced` ; nouveau code d'erreur `host_replaced`.
- Une régie remplacée oublie code et session et ne tente plus de se reconnecter comme
  animateur (pas de reprise en boucle entre deux appareils).
- Bonus : une régie qui se reconnecte après une coupure reprend sa place immédiatement grâce à
  sa session (plus d'attente de la détection de l'ancienne connexion morte).

## Impact

- Specs : `lobby`, `protocole-temps-reel`, `ihm-animateur`.
- Code : `app/protocol.py`, `app/main.py`, `public/animateur/index.html`, `public/host.js`,
  `tests/conftest.py`, `tests/test_app.py`.
