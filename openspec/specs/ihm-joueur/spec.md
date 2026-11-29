# Interface joueur — Specification

## Purpose

Fournir à chaque joueur une page dédiée, servie à la racine du site (`/`), mobile d'abord,
centrée sur un bouton buzzer maximal, avec un retour immédiat et une reconnexion transparente.
Elle ne contient aucun contrôle ni lien vers la régie animateur.

## Requirements

### Requirement: Connexion simplifiée

The page SHALL ask only for a name on first visit (2–24 caractères), store the returned
`token` in `localStorage`, and on later visits reconnect automatically without asking
anything. Once registered, the page SHALL offer no way to change the name; it displays the
name returned by `welcome`. On `error/name_taken` the page asks for another name. On
`error/lobby_full` the page shows the name form with a message saying the game is full and
that the host must add a place.

### Requirement: Fin de partie imposée par l'animateur

On receiving `{type:"gameReset"}`, the page SHALL delete the stored `token`, SHALL NOT
auto-reconnect with it, and SHALL show the name form again with the message
« L'animateur a lancé une nouvelle partie ».

### Requirement: Bouton buzzer plein écran

The page SHALL display a full-screen buzzer button, enabled only while the phase is `active`
and the player has not buzzed yet in this round. On press (`pointerdown`, or Space/Enter on a
keyboard) it SHALL send `{type:"buzz"}` immediately (no confirmation dialog, no debounce
delaying the send). The buzzer and page colours SHALL reflect the state: waiting (muted),
active (bright, pulsing), buzzed (green, showing the player's rank in the buzz order).

#### Scenario: Le joueur buzzer

- **WHEN** the player taps the buzzer during an active round
- **THEN** the client sends `buzz` at once, the button becomes disabled with a local
  confirmation, and the server's `buzz` event confirms the recorded server time

### Requirement: Retour visuel

The page SHALL show: connection status, the round number and chrono, the player's own buzz
time (server ms) and rank once recorded, and the player's current score from the live
scoreboard.

### Requirement: Annonce du gagnant du point

On `pointAwarded`, every player's page SHALL show a full-screen announcement for about 3.5 s:
« +1 point ! » for the winner, « Point pour <nom> » for the others. Afterwards, while the
round stays `ended`, the status line SHALL keep showing « Tu gagnes le point ! » or
« Point pour <nom> », including after a reconnection (`welcome.state.winner`).

### Requirement: États hors manche

The page SHALL clearly indicate when no round is active (« En attente du morceau… »), when
the round is paused (« En pause », amber buzzer labelled PAUSE, chrono frozen), or when the
round is ended, with the buzzer disabled. When the pause is cancelled, players who have not
buzzed yet can buzz again and the chrono continues.
