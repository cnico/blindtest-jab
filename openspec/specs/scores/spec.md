# Scores — Specification

## Purpose

Attribuer un point au gagnant désigné par l'animateur à la fin de chaque manche et diffuser
le tableau des scores en continu à tous les clients — sans aucune base de données.

## Requirements

### Requirement: Attribution d'un point par l'animateur

The system SHALL let the host send `{type:"award", playerId}` only while the phase is
`ended` (or `paused`, which first ends the round, see `manche-chrono`) and only once per round. The player's score SHALL increment by 1 and the attribution
SHALL be recorded with the round number (history kept in memory for the session). An
unknown `playerId` SHALL be rejected with `{type:"error", code:"bad_message"}`.

#### Scenario: L'animateur désigne le gagnant

- **WHEN** round 2 is `ended` and the host sends `{type:"award", playerId:"p3"}`
- **THEN** p3's score increases by 1 and all clients receive the updated `scoreboard`

### Requirement: Annonce du gagnant du point à tous

On each successful `award`, the system SHALL broadcast to every client (players and host)
`{type:"pointAwarded", round, playerId, name}`, before the updated `scoreboard`. The current
round's winner SHALL also be part of the state (`winner: {playerId, name}` or `null`) sent in
`welcome`, so that a client (re)connecting after the award sees it; it is reset when a new
round starts or the round is skipped.

#### Scenario: Tous les joueurs apprennent qui a gagné

- **WHEN** the host awards the point of round 1 to « Léa »
- **THEN** every player, Léa included, receives `{type:"pointAwarded", round:1, playerId, name:"Léa"}`

#### Scenario: Double attribution sur la même manche

- **WHEN** the host sends `award` twice for the same round
- **THEN** the second is rejected with `{type:"error", code:"already_awarded"}`

#### Scenario: Attribution hors manche terminée

- **WHEN** the host sends `award` while phase is `active` or `idle`
- **THEN** the server rejects it with `{type:"error", code:"not_ended"}`

### Requirement: Tableau des scores diffusé en continu

The system SHALL broadcast
`{type:"scoreboard", scores:[{playerId, name, score, online}]}` sorted by score descending
then name ascending on every change, and SHALL include it in `welcome.state`.

### Requirement: Correction manuelle du score

The system SHALL let the host send `{type:"adjustScore", playerId, delta}` with `delta` equal to
`1` or `-1`, at any time of the game and whatever the round phase, to add or remove one point.
The adjustment does not change the round (no winner, no award history). A score SHALL never go
below 0 (`error/score_min`); an unknown player or another `delta` is rejected with
`bad_message`. The server broadcasts the new `scoreboard` and `lobby`.

#### Scenario: Point retiré après une erreur d'attribution

- **WHEN** Bob has 2 points and the host sends `adjustScore` with `delta:-1` for Bob
- **THEN** Bob has 1 point and every client receives the updated scoreboard

### Requirement: Reset des scores

The system SHALL let the host send `{type:"resetScores"}` to set all scores to 0 (award
history cleared) and restart the round counter: the round counter returns to 0 so that the
next `startRound` is round 1, and any round in progress (`active`, `paused` or `ended`) is
cancelled — phase `idle`, buzz list, KO list and winner cleared. Players stay registered and
connected. The server broadcasts `{type:"round", phase:"idle", round:0}`, an empty `buzzes`
list, the new `scoreboard` and the `lobby`.

#### Scenario: Remise à zéro en cours de partie

- **WHEN** round 2 is `active`, Léa has 1 point, and the host sends `resetScores`
- **THEN** all clients receive `round/idle` with `round:0`, Léa's score is 0, and the next
  `startRound` starts round 1

### Requirement: Persistance optionnelle sans base de données

The system SHALL optionally snapshot players (with tokens), scores and round number to
`data/state.json` (debounced
1 s after each change, plus on SIGTERM) and SHALL reload it at startup if present and valid.
If the file is absent or invalid, the server starts empty. No external database is used;
`data/` is gitignored.

#### Scenario: Redémarrage du serveur

- **WHEN** the app container restarts (déploiement ou crash) with a valid `data/state.json`
- **THEN** players (with tokens, all offline), scores and round number are restored; buzz
  lists are not and the phase restarts at `idle`
