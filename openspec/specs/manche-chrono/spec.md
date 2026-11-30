# Manches et chrono — Specification

## Purpose

Modéliser le cycle d'une manche de blind test — démarrage par l'animateur, chrono, fin de
manche — avec un numéro de manche auto-incrémenté et un horodatage de début généré côté
serveur, partagé identiquement par tous les clients.

## Requirements

### Requirement: Démarrage d'une manche

The system SHALL let the host start a round with `{type:"startRound", track?}` where
`track = {title?, url?}` is optional metadata about the music (display only). The round
number SHALL auto-increment, `startedAt` SHALL be set to the server clock in ms, the phase
SHALL become `active`, and the buzz list SHALL be cleared.

#### Scenario: L'animateur lance la manche 1 avec un titre de morceau

- **WHEN** the host sends `{type:"startRound", track:{title:"Daft Punk — One More Time"}}`
- **THEN** all clients receive
  `{type:"round", phase:"active", round:1, startedAt:<ms>, track:{…}}`

### Requirement: Une seule manche active à la fois

The system SHALL accept `startRound` from phase `idle` or `ended`, and SHALL reject it
while the phase is `active` or `paused` with `{type:"error", code:"round_in_progress"}`; the
host must end the current round first.

### Requirement: Pause de la manche

The system SHALL let the host send `{type:"pauseRound"}` while the phase is `active`: the
server records `pausedAt` (server ms), switches the phase to `paused` and broadcasts
`{type:"round", phase:"paused", round, startedAt, pausedAt}`. While `paused`, buzzes are
ignored and the chrono is frozen at `pausedAt - startedAt`. Outside `active`, `pauseRound` is
rejected with `not_active`. From `paused` the host can:

- `{type:"resumeRound"}` (annuler la pause): `startedAt` is shifted forward by the pause
  duration so the chrono continues where it stopped, the phase returns to `active`, the buzz
  list is cleared so that players who are not KO can buzz again (KO players stay blocked, see
  `buzzer-ordre`) and the server broadcasts
  `{type:"round", phase:"active", round, startedAt, track, resumed:true, buzzes:[], ko}`. Outside `paused`,
  `resumeRound` is rejected with `not_paused`;
- `award`: the round is first ended at `pausedAt` (a `round` message with phase `ended` and
  the final `buzzes` are broadcast), then the point is awarded;
- `endRound`: the round ends with `endedAt = pausedAt`;
- `resetRound`: the round is skipped without a point and the phase returns to `idle`;
- `markKo`: mark a player who buzzed as wrong (KO), see `buzzer-ordre`.

#### Scenario: Pause puis reprise

- **WHEN** the host pauses after 4 s of round, waits 30 s, then sends `resumeRound`
- **THEN** the chrono shows 4 s at resume time and keeps running from there

#### Scenario: Bonne réponse pendant la pause

- **WHEN** the round is `paused` and the host awards the point to the first buzzer
- **THEN** clients receive `round/ended` then the updated scoreboard, and the next round can be started

### Requirement: Manche terminée soldée avant la suivante

From phase `ended`, the system SHALL accept `startRound` only once the round is settled: a
point has been awarded (`award`). Otherwise it SHALL reject it with
`{type:"error", code:"round_not_closed"}`; the host must either award the point or skip the
round (`resetRound`, back to `idle`).

#### Scenario: Manche suivante sans point attribué

- **WHEN** the round is `ended`, no point was awarded, and the host sends `startRound`
- **THEN** the host receives `error/round_not_closed` and the phase stays `ended`

#### Scenario: Manche passée

- **WHEN** the round is `ended`, the host sends `resetRound` then `startRound`
- **THEN** the next round starts normally

### Requirement: Chrono de référence serveur

The system SHALL broadcast `startedAt` (server ms) in the `round` message; clients SHALL
display the elapsed time as `estimatedServerNow - startedAt`, refreshed at least every
100 ms, using the clock offset estimated by ping/pong (voir `protocole-temps-reel`).

#### Scenario: Affichage du chrono à 10 s de la manche

- **WHEN** 10 000 ms of server time have elapsed since `startedAt`
- **THEN** every connected client displays `00:10.000` à ±100 ms près

### Requirement: Fin de manche

The system SHALL let the host send `{type:"endRound"}` during an active round; the server
sets `endedAt` (server ms), switches the phase to `ended`, stops accepting buzzes and
broadcasts the final buzz list ordered by arrival time. `endRound` outside phase `active`
SHALL be rejected with `{type:"error", code:"not_active"}`.

#### Scenario: L'animateur termine la manche

- **WHEN** the host sends `{type:"endRound"}` while phase is `active` (or `paused`)
- **THEN** all clients receive `{type:"round", phase:"ended", round, startedAt, endedAt}`
  and `{type:"buzzes", list:[…]}` triée par `at` puis `seq`

### Requirement: L'audio reste hors application

The system SHALL NOT stream any audio. The music is played on the host's own device (or
shared in the room); `track.url` is only a reference link shown to the host (ex. YouTube),
never used for synchronization — the server clock and the chrono are the only time source.

### Requirement: Retour en phase idle

The system SHALL allow the host to send `{type:"resetRound"}` from phase `ended` (or
`paused`) to return
to `idle` (round counter kept, buzz list cleared) without awarding a point. `resetRound`
outside phase `ended` SHALL be rejected with `{type:"error", code:"not_ended"}`.
