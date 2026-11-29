# Lobby (gestion des joueurs) — Specification

## Purpose

Permettre à l'animateur de paramétrer le nombre de joueurs attendus et à chaque joueur de
rejoindre la partie avec un nom, avec une liste des participants visible en temps réel par
l'animateur et par les joueurs.

## Requirements

### Requirement: Paramétrage du nombre de joueurs par l'animateur

The system SHALL let the host set an expected player count between 1 and 64 via
`{type:"setExpectedPlayers", count}`; out-of-range values are rejected with
`{type:"error", code:"bad_message"}`. The value is part of the lobby state broadcast to all.

#### Scenario: L'animateur règle 8 joueurs

- **WHEN** the host sends `{type:"setExpectedPlayers", count:8}`
- **THEN** all clients receive `{type:"lobby", expected:8, players:[…]}`

### Requirement: Connexion d'un joueur avec un nom

The system SHALL accept a player name of 2 to 24 characters (trimmed, non-empty).
A name outside these bounds SHALL be rejected with `{type:"error", code:"bad_message"}`.

### Requirement: Nom unique parmi les joueurs inscrits

The system SHALL reject, with `{type:"error", code:"name_taken"}`, a new player whose name
is already used by any registered player of the current game, **online or offline**. Names
are compared after trimming and case-insensitively (« Léa » = « léa »). Only the holder of
the player's token can come back under that name.

#### Scenario: Deux joueurs choisissent le même nom

- **WHEN** a player named "Léa" is registered and another client sends `hello` without its token and with name "Léa"
- **THEN** the second receives `error/name_taken` and is not added to the lobby

#### Scenario: Nom d'un joueur hors ligne

- **WHEN** "Léa" is offline and a new client sends `hello` without token with name "léa"
- **THEN** the client receives `error/name_taken`; "Léa" keeps her place and score

### Requirement: Nom figé pendant la partie

The system SHALL NOT allow a player to change their name during a game: no rename message
exists, and on a token reconnection the `name` field of `hello` is ignored — the server keeps
the name registered at first connection and returns it in `welcome`.

#### Scenario: Reconnexion avec un autre nom

- **WHEN** player "Léa" reconnects with her token and `name:"Zoé"`
- **THEN** the server re-attaches her as "Léa" and the lobby is unchanged

### Requirement: Nouvelle partie

The system SHALL let the host send `{type:"newGame"}` to start a fresh game: all players
(and their tokens) are deleted, scores, award history, round counter and buzz list are reset,
the phase returns to `idle` (the expected player count is kept). The server SHALL send
`{type:"gameReset"}` to every player then close their connections, broadcast the empty
lobby and scoreboard to the host, and overwrite the snapshot. The host stays connected.

#### Scenario: L'animateur lance une nouvelle partie

- **WHEN** the host sends `{type:"newGame"}` while 6 players are registered
- **THEN** each player receives `gameReset` and is disconnected, the host sees an empty lobby,
  and old tokens are no longer recognized (a reconnection with them is a first connection)

### Requirement: Liste des joueurs diffusée en temps réel

The system SHALL broadcast `{type:"lobby", expected, players:[{id, name, online, score}]}`
to host and players on every join, leave, reconnect, expected-count change or score change.

#### Scenario: Un joueur rejoint

- **WHEN** a new player completes `hello`
- **THEN** every connected client (host included) receives the updated `lobby` message

### Requirement: Accès animateur protégé par un code

The system SHALL require the host to present the `HOST_CODE` configured in the server
environment (`{type:"hello", role:"host", code}`). A wrong code yields
`{type:"error", code:"bad_code"}` and grants no host rights. If `HOST_CODE` is unset,
host access is open (development only, never in production).

#### Scenario: Mauvais code animateur

- **WHEN** a client sends `{type:"hello", role:"host", code:"0000"}` while `HOST_CODE=1234`
- **THEN** the server replies `error/bad_code` and the client gets no host UI

### Requirement: Un seul animateur

The system SHALL accept only one host connection at a time; a second host attempt receives
`{type:"error", code:"host_taken"}`. The role is released as soon as the host connection
closes (or after the heartbeat timeout if it drops silently) and can be reclaimed with the code.

#### Scenario: Second animateur

- **WHEN** a host is already connected and another client sends a valid `hello` with `role:"host"`
- **THEN** the second client receives `error/host_taken`
