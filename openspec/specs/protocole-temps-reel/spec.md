# Protocole temps réel — Specification

## Purpose

Garantir un canal temps réel persistant et fiable entre l'animateur, les joueurs et le serveur,
avec une horloge unique (serveur) servant de référence pour tous les horodatages à la
milliseconde des buzzers et des manches.

## Requirements

### Requirement: Connexion WebSocket persistante

The system SHALL expose a single WebSocket endpoint at `/ws` accepting text JSON messages
with a mandatory `type` field, and SHALL keep the connection open for the whole session
(no polling fallback).

#### Scenario: Client opens the endpoint

- **WHEN** a browser opens a WebSocket to `wss://<hote>/ws` (or `ws://` en local)
- **THEN** the server accepts the upgrade and waits for a `hello` message

#### Scenario: Invalid frame

- **WHEN** a frame is not valid JSON or has no `type` field
- **THEN** the server sends `{type:"error", code:"bad_message"}` and keeps the connection open

### Requirement: Identification par rôle et reconnexion par token

The system SHALL identify each client as `host` (animateur) or `player`. Each player receives
a `token` that the client persists in `localStorage`, so a reconnection (réseau coupé, page
rechargée) restores the identity, the name and the score without rien ressaisir.

#### Scenario: Première connexion d'un joueur

- **WHEN** a player sends `{type:"hello", role:"player", name:"Léa"}`
- **THEN** the server creates a player id, returns
  `{type:"welcome", role:"player", id, token, state}` and broadcasts the updated lobby

#### Scenario: Reconnexion avec token

- **WHEN** a client sends `{type:"hello", role:"player", token:"…", name:"Léa"}`
- **THEN** the server re-attaches the existing player (same id, registered name and score
  preserved — the sent `name` is ignored) and marks it online

#### Scenario: Token inconnu

- **WHEN** a client sends `hello` with a token the server does not know (ex. redémarrage sans snapshot)
- **THEN** the server ignores the token and treats the message as a first connection with `name`

### Requirement: Horloge serveur comme seule source de vérité

The system SHALL timestamp every buzz and every round event with the server clock
(`int(time.time() * 1000)`, précision milliseconde) at the moment the message is received. Client clocks
SHALL NOT be used for ordering. Clients estimate the server clock offset via `ping`/`pong`
only to display the chrono.

#### Scenario: Synchronisation ping/pong

- **WHEN** a client sends `{type:"ping", c:<clientNow>}`
- **THEN** the server replies `{type:"pong", c:<clientNow>, s:<serverNow>}` and the client
  updates its offset estimate as `s - c - rtt/2` (meilleur échantillon, RTT minimal)

### Requirement: Heartbeat et détection des déconnexions

The system SHALL send a protocol-level ping every 15 s and SHALL consider a client
disconnected after 45 s without any frame. A disconnected player is marked offline in the
lobby but keeps its score and can reconnect with its token.

#### Scenario: Joueur perd le réseau

- **WHEN** no frame is received from a player for 45 s
- **THEN** the server marks the player offline and broadcasts the updated lobby

### Requirement: Snapshot complet de l'état à la (re)connexion

The system SHALL include in `welcome.state` the complete current state: phase
(`idle` / `active` / `ended`), round number, `startedAt`, `endedAt`, `track`, whether the
current round has been awarded, full ordered buzz list, scoreboard and lobby — so a client joining mid-game sees a consistent view.

#### Scenario: Joueur rejoint en pleine manche

- **WHEN** a player connects while round 3 is `active` with 2 buzzes already recorded
- **THEN** `welcome.state` contains `phase:"active"`, `startedAt` and the full buzz list

### Requirement: Messages d'erreur structurés

The system SHALL report all rejected actions as `{type:"error", code, message}` with a stable
`code` (`bad_message`, `bad_code`, `host_taken`, `name_taken`, `lobby_full`, `below_players`, `forbidden`,
`round_in_progress`, `round_not_closed`, `not_active`, `not_paused`, `not_ended`, `already_awarded`, `already_ko`,
`player_ko`, `score_min`, `removed`, `host_replaced`), without closing the
connection. The player-only message `leave` sent by a non-player SHALL be rejected with
`forbidden`. Host-only messages (`setExpectedPlayers`, `startRound`, `endRound`, `pauseRound`,
`resumeRound`, `markKo`, `resetRound`, `adjustScore`,
`award`, `resetScores`, `newGame`, `removePlayer`, `logout`) sent by a non-host client SHALL be rejected with `forbidden`.
