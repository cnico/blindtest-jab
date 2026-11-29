# Interface animateur — Specification

## Purpose

Fournir à l'animateur une page full page (`/#/animateur`) regroupant tous les contrôles de la
partie et une vision temps réel complète : lobby, chrono, classement des buzz, scores.

## Requirements

### Requirement: Accès et configuration du lobby

The page SHALL ask for the host code first, then display: a control to set the expected
player count, and the live list of players (name, online/offline badge, score).

### Requirement: Contrôles de manche et chrono

The page SHALL provide: a start-round button with optional track title/URL inputs, a large
chrono (`mm:ss.mmm`) driven by the server clock, the round number, an end-round button and
a reset-scores button.

### Requirement: Classement des buzz en direct

The page SHALL list the current round's buzzes in arrival order: rank, player name, server
timestamp (`hh:mm:ss.mmm`) and delta in ms from the first buzz. When the phase is `ended`,
clicking a row SHALL send `{type:"award", playerId}` for that player.

#### Scenario: Désignation du gagnant

- **WHEN** the round is `ended`, buzzes ranked 1..5 are displayed, and the host clicks rank 1
- **THEN** the client sends `award` for rank 1 and the scoreboard updates everywhere

### Requirement: Tableau des scores en continu

The page SHALL render the live `scoreboard` (name, score, online status), sorted as received
from the server.

### Requirement: Indicateur de connexion et reconnexion auto

The page SHALL display the WebSocket status (connecté / reconnexion…) and SHALL reconnect
automatically with exponential backoff, re-sending `hello` with the host code.
