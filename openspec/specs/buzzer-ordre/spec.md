# Buzzer et ordre d'appui — Specification

## Purpose

Enregistrer l'appui de chaque joueur sur le bouton réponse avec l'heure exacte de réception
côté serveur (milliseconde) et conserver l'ordre de **tous** les buzz d'une manche, pour que
l'animateur voie précisément qui a appuyé en premier, deuxième, etc.

## Requirements

### Requirement: Un buzz par joueur et par manche

The system SHALL accept only the first `{type:"buzz"}` of each player while the phase is
`active`, and SHALL ignore any further buzz from the same player in the same round
(idempotent, no error). The client disables its button after buzzing. Exception: when the
host resumes a paused round, the buzz list is cleared and players who are not KO may buzz
again (see `manche-chrono`).

### Requirement: Joueur KO (mauvaise réponse)

While the round is `paused`, the system SHALL let the host send `{type:"markKo", playerId}`
for a player who has buzzed in the current round. The player is added to the round's KO list
and the server broadcasts `{type:"ko", round, playerId, name}` to all clients. A KO player's
buzzes SHALL be ignored until the end of the round, and a KO player cannot be awarded the
point (`error/player_ko`). Errors: outside `paused` → `not_paused`; player who has not
buzzed → `bad_message`; already KO → `already_ko`. The KO list (`ko: [{playerId, name}]`)
is part of the state sent in `welcome` and is cleared when a new round starts or the round is
skipped.

#### Scenario: Mauvaise réponse puis reprise

- **WHEN** Léa and Bob buzzed, the host pauses, marks Léa KO and resumes the round
- **THEN** Léa's buzzes are ignored until the end of the round while Bob can buzz again

#### Scenario: Double appui rapide

- **WHEN** a player sends two `buzz` messages 50 ms apart in the same round
- **THEN** only the first is recorded; the second is silently ignored

### Requirement: Horodatage serveur à la milliseconde avec départage

The system SHALL record each accepted buzz as `{playerId, name, at, seq}` where `at` is
`int(time.time() * 1000)` on the server at message reception and `seq` is a server-side monotonic counter
used to break exact-millisecond ties. The official order is by `at`, then `seq`.

#### Scenario: Deux buzz dans la même milliseconde

- **WHEN** two buzz messages arrive within the same millisecond
- **THEN** the one with the lower `seq` (arrivée traitée en premier) is ranked first

### Requirement: Diffusion immédiate et historisation complète

The system SHALL broadcast each accepted buzz immediately to all clients as
`{type:"buzz", playerId, name, at, seq}`, and SHALL retain the full ordered list for the
round, included in `welcome.state` and sent after `endRound` as `{type:"buzzes", list}`.

#### Scenario: Troisième buzz de la manche

- **WHEN** a third player buzzes 4 213 ms after the first buzz
- **THEN** the host UI inserts it at rank 3 with its server timestamp and a delta of
  `+4213 ms` from the first buzz

### Requirement: Reset de la liste à chaque nouvelle manche

The system SHALL clear the buzz list when a new round starts (`startRound`).

### Requirement: Buzz hors manche active

The system SHALL ignore `buzz` messages received while the phase is not `active`
(`idle` or `ended`), without sending an error.

### Requirement: Latence réseau exclue du classement

The system SHALL rank buzzes exclusively by server reception time (`at`, `seq`), never by
any client-sent timestamp, so network jitter cannot reorder the results.
