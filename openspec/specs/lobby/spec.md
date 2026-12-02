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

### Requirement: Nombre de joueurs limité au nombre attendu

When an expected player count is set (`expected > 0`), the system SHALL reject a **new**
player (first connection, no known token) with `{type:"error", code:"lobby_full"}` once the
number of registered players — online or offline, offline players keep their place — reaches
`expected`. A reconnection with a known token SHALL always be accepted. When `expected` is 0
(not set), the number of players is not limited.

#### Scenario: Partie complète

- **WHEN** `expected` is 2, "Léa" and "Bob" are registered, and a new client sends `hello` with name "Zoé"
- **THEN** the client receives `error/lobby_full` and is not added to the lobby

#### Scenario: Reconnexion dans une partie complète

- **WHEN** the game is full and "Léa", offline, reconnects with her token
- **THEN** she is re-attached normally

### Requirement: Hausse libre, baisse bornée par les inscrits

The host SHALL always be able to raise the expected player count (within 1–64), including
during a game, which opens new places. The system SHALL reject, with
`{type:"error", code:"below_players"}`, a count lower than the number of registered players;
hence when the game is full (registered = expected) the count can no longer be lowered.

#### Scenario: Baisse refusée quand tout le monde est là

- **WHEN** `expected` is 4 and 4 players are registered, and the host sends `setExpectedPlayers` with `count:3`
- **THEN** the host receives `error/below_players` and `expected` stays 4

#### Scenario: Ouverture d'une place en cours de partie

- **WHEN** the game is full at 4 and the host sends `setExpectedPlayers` with `count:5`
- **THEN** all clients receive the lobby with `expected:5` and one new player can join

### Requirement: Connexion d'un joueur avec un nom

The system SHALL accept a player name of 2 to 24 characters (trimmed, non-empty).
A name outside these bounds SHALL be rejected with `{type:"error", code:"bad_message"}`.

### Requirement: Nom unique parmi les joueurs inscrits

The system SHALL reject, with `{type:"error", code:"name_taken"}`, a new player whose name
is already used by any registered player of the current game, **online or offline**. Names
are compared after trimming and case-insensitively (« Léa » = « léa »). Only the holder of
the player's token can come back under that name, except for a player who **left** the game
(see « Départ volontaire d'un joueur »), whose name anyone can take over.

#### Scenario: Deux joueurs choisissent le même nom

- **WHEN** a player named "Léa" is registered and another client sends `hello` without its token and with name "Léa"
- **THEN** the second receives `error/name_taken` and is not added to the lobby

#### Scenario: Nom d'un joueur hors ligne

- **WHEN** "Léa" is offline and a new client sends `hello` without token with name "léa"
- **THEN** the client receives `error/name_taken`; "Léa" keeps her place and score

### Requirement: Départ volontaire d'un joueur

The system SHALL let a player send `{type:"leave"}` (non-players receive `forbidden`). The
player is marked `left` (lobby field `left: true`) and offline, keeps their place and score,
their token is invalidated, the connection stays open without the player role, and the server
answers `{type:"leftGame"}` then broadcasts `lobby` and `scoreboard`. A later `hello` with the
same name (case-insensitive), from any device, SHALL take over that player: same id, name and
score, a new token, no longer `left` — even when the game is full, since the place is already
theirs. The `left` flag is saved in the snapshot.

#### Scenario: Le nom repris retrouve le score

- **WHEN** Léa (2 points) leaves a full game (2/2), Zoé is then refused with `lobby_full`, and
  a client joins with the name « léa »
- **THEN** that client is welcomed as Léa with 2 points and a new token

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

### Requirement: Retrait d'un joueur par l'animateur

The system SHALL let the host send `{type:"removePlayer", playerId}` at any time to remove a
player from the game: the player, their score, their buzz and KO of the current round are
deleted, which frees a place for a new player (the expected count is unchanged). The server
SHALL send `{type:"playerRemoved", playerId, name}` to the removed player's connections then
close them, broadcast `playerRemoved` to everyone, then `buzzes`, `lobby` and `scoreboard`. A
later `hello` with the removed player's token SHALL be answered once with `error/removed`
(no silent re-registration); the person may then join again with a name if a place is free.
An unknown `playerId` is rejected with `bad_message`.

#### Scenario: Place libérée pour un nouveau joueur

- **WHEN** the lobby is full (2/2), and the host removes Léa
- **THEN** Léa returns to the join form with « L'animateur t'a retiré de la partie », the lobby
  shows 1/2, and Zoé, refused before, can now join

#### Scenario: Reconnexion d'un joueur retiré

- **WHEN** Léa was offline when removed and her page reconnects with her old token
- **THEN** she receives `error/removed`, is not re-registered, and sees the join form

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
closes (or after the heartbeat timeout if it drops silently), or as soon as the host sends
`{type:"logout"}`, and can be reclaimed with the code.

#### Scenario: Second animateur

- **WHEN** a host is already connected and another client sends a valid `hello` with `role:"host"`
- **THEN** the second client receives `error/host_taken`

#### Scenario: Animateur qui libère la régie

- **WHEN** the host sends `{type:"logout"}`
- **THEN** the server answers `{type:"loggedOut"}`, the connection stays open without the host
  role (host-only messages are now `forbidden`), the game state is kept, and another client can
  open the régie with the code

### Requirement: Session de régie et prise de main forcée

On each host `welcome`, the server SHALL include a `session` id; the régie page keeps it for the
tab (`sessionStorage`) and sends it back in later `hello` messages. While a host is connected:

- a `hello` with the correct code and the current `session` (same régie reconnecting after a
  network drop) SHALL be accepted at once;
- a `hello` with the correct code and `force: true` (« Prendre la main ») SHALL be accepted and
  a new `session` issued;
- otherwise the answer is `error/host_replaced` if the `hello` carries an older `session` (that
  page was replaced and SHALL NOT retry), or `error/host_taken` without `session`.

In the first two cases the previous host connection loses the role and receives
`{type:"hostReplaced"}`; its later closing SHALL NOT release the régie. A wrong code is always
rejected with `bad_code`, even with `force`. The game state is untouched. `logout` clears the
session.

#### Scenario: Reprise de la régie après perte du contrôle

- **WHEN** the host's phone is lost with the régie open, and another device enters the code
  then confirms « Prendre la main »
- **THEN** the new device gets the régie with the game as it was, the lost phone (if still
  connected) shows « Un autre animateur a pris la main » and stops reconnecting as host

#### Scenario: Reconnexion immédiate de sa propre régie

- **WHEN** the host's connection drops and the page reconnects before the server noticed it
- **THEN** the `hello` with its `session` is accepted at once (no `host_taken`)
