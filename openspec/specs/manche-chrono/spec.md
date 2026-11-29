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
while the phase is `active` with `{type:"error", code:"round_in_progress"}`; the host must
end the current round first.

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

- **WHEN** the host sends `{type:"endRound"}` while phase is `active`
- **THEN** all clients receive `{type:"round", phase:"ended", round, startedAt, endedAt}`
  and `{type:"buzzes", list:[…]}` triée par `at` puis `seq`

### Requirement: L'audio reste hors application

The system SHALL NOT stream any audio. The music is played on the host's own device (or
shared in the room); `track.url` is only a reference link shown to the host (ex. YouTube),
never used for synchronization — the server clock and the chrono are the only time source.

### Requirement: Retour en phase idle

The system SHALL allow the host to send `{type:"resetRound"}` from phase `ended` to return
to `idle` (round counter kept, buzz list cleared) without awarding a point. `resetRound`
outside phase `ended` SHALL be rejected with `{type:"error", code:"not_ended"}`.
