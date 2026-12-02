# Interface joueur — Specification

## Purpose

Fournir à chaque joueur une page dédiée, servie à la racine du site (`/`), mobile d'abord,
centrée sur un bouton buzzer maximal, avec un retour immédiat et une reconnexion transparente.
Elle ne contient aucun contrôle ni lien vers la régie animateur.

## Requirements

### Requirement: Connexion simplifiée

The page SHALL ask only for a name on first visit (2–24 caractères), store the returned
`token` in `localStorage`, and on later visits reconnect automatically without asking
anything. Once registered, the page SHALL offer no way to change the name; it displays the
name returned by `welcome`. On `error/name_taken` the page asks for another name. On
`error/lobby_full` the page shows the name form with a message saying the game is full and
that the host must add a place.

### Requirement: Fin de partie imposée par l'animateur

On receiving `{type:"gameReset"}`, the page SHALL delete the stored `token`, SHALL NOT
auto-reconnect with it, and SHALL show the name form again with the message
« L'animateur a lancé une nouvelle partie ».

### Requirement: Joueur retiré par l'animateur

On receiving `playerRemoved` for its own `playerId`, or `error/removed` when reconnecting, the
page SHALL delete the stored `token` and show the name form with the message « L'animateur t'a
retiré de la partie. Tu peux la rejoindre à nouveau s'il reste une place. ». When another
player is removed, the page SHALL drop them from its scores and ranking.

### Requirement: Quitter la partie

The game screen SHALL show a « Quitter la partie » button in the footer, away from the buzzer.
It opens a confirmation dialog (« Rester » / « Quitter ») explaining that the score is kept and
found again by joining with the same name, and that someone else may take that name meanwhile.
Confirming sends `leave`, deletes the stored token and shows the join form with the name
prefilled and the message « Tu as quitté la partie. Rejoins-la avec le même nom pour retrouver
ton score. ». Without connection, the page stays in the game and shows a toast.

### Requirement: Écran maintenu allumé

Once the player has joined, the page SHALL ask the browser to keep the screen on (Screen Wake
Lock API, when available, re-requested when the tab becomes visible again), so that the phone
does not go to sleep between two rounds.

### Requirement: Bouton buzzer plein écran

The page SHALL display a full-screen buzzer button, enabled only while the phase is `active`
and the player has not buzzed yet in this round. On press (`pointerdown`, or Space/Enter on a
keyboard) it SHALL send `{type:"buzz"}` immediately (no confirmation dialog, no debounce
delaying the send). The buzzer and page colours SHALL reflect the state: waiting (muted),
active (bright, pulsing), buzzed (green, showing the player's rank in the buzz order).

#### Scenario: Le joueur buzzer

- **WHEN** the player taps the buzzer during an active round
- **THEN** the client sends `buzz` at once, the button becomes disabled with a local
  confirmation, and the server's `buzz` event confirms the recorded server time

### Requirement: Retour visuel

The page SHALL show: connection status, the round number and chrono, the player's own buzz
time (server ms) and rank once recorded, and the player's current score from the live
scoreboard.

### Requirement: Rang au classement

Next to their score, the page SHALL show the player's rank in the game ranking, computed from
all players' scores (live `scoreboard` completed with lobby players who joined since): rank =
1 + the number of players with strictly more points. It is written « 1er », « 2nd », then
« 3ème », « 4ème »…; when several players share the same score, « ex-aequo (N joueurs) » is
appended, N being the number of players with that score. No rank SHALL be shown while no point
has been awarded yet (all scores at 0, e.g. at the start or after a scores reset).

#### Scenario: Égalité en tête

- **WHEN** Léa and Bob have 1 point and Zoé and Ali have 0
- **THEN** Léa and Bob see « 1er ex-aequo (2 joueurs) », Zoé and Ali see « 3ème ex-aequo (2 joueurs) »

### Requirement: Joueur KO

When the player has been marked KO by the host (`ko` message or `welcome.state.ko`), the page
SHALL immediately — while the round is still paused — and until the end of the round, keep
the buzzer disabled (red « KO ») and display « Mauvaise réponse, vous rejouerez à la
prochaine manche ».

### Requirement: Annonce du gagnant du point

On `pointAwarded`, every player's page SHALL show a full-screen announcement for about 3.5 s:
« +1 point ! » for the winner, « Point pour <nom> » for the others. Afterwards, while the
round stays `ended`, the status line SHALL keep showing « Tu gagnes le point ! » or
« Point pour <nom> », including after a reconnection (`welcome.state.winner`).

### Requirement: États hors manche

The page SHALL clearly indicate when no round is active (« En attente du morceau… »), when
the round is paused (« En pause », amber buzzer labelled PAUSE, chrono frozen), or when the
round is ended, with the buzzer disabled. When the pause is cancelled, players who have not
buzzed yet can buzz again and the chrono continues.
