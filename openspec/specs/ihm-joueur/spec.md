# Interface joueur — Specification

## Purpose

Fournir à chaque joueur une page full page (`/#/joueur`) centrée sur un bouton buzzer
maximal, avec un retour immédiat et une reconnexion transparente.

## Requirements

### Requirement: Connexion simplifiée

The page SHALL ask only for a name on first visit (2–24 caractères), store the returned
`token` in `localStorage`, and on later visits reconnect automatically without asking
anything.

### Requirement: Bouton buzzer plein écran

The page SHALL display a full-screen buzzer button, enabled only while the phase is `active`
and the player has not buzzed yet in this round. On press it SHALL send `{type:"buzz"}`
immediately (no confirmation dialog, no debounce delaying the send).

#### Scenario: Le joueur buzzer

- **WHEN** the player taps the buzzer during an active round
- **THEN** the client sends `buzz` at once, the button becomes disabled with a local
  confirmation, and the server's `buzz` event confirms the recorded server time

### Requirement: Retour visuel

The page SHALL show: connection status, the round number and chrono, the player's own buzz
time (server ms) once recorded, and the player's current score from the live scoreboard.

### Requirement: États hors manche

The page SHALL clearly indicate when no round is active (« En attente du morceau… ») or when
the round is ended, with the buzzer disabled.
