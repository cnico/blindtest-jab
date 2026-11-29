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

The system SHALL accept a player name of 2 to 24 characters (trimmed, non-empty) and SHALL
reject a name already used by an online player with `{type:"error", code:"name_taken"}`.
A disconnected player's name may be reclaimed via its token reconnection.

#### Scenario: Deux joueurs choisissent le même nom

- **WHEN** an online player is named "Léa" and another client sends `hello` with name "Léa"
- **THEN** the second receives `error/name_taken` and is not added to the lobby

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
`{type:"error", code:"host_taken"}`. If the host disconnects, the role is released after the
heartbeat timeout and can be reclaimed with the code.

#### Scenario: Second animateur

- **WHEN** a host is already connected and another client sends a valid `hello` with `role:"host"`
- **THEN** the second client receives `error/host_taken`
