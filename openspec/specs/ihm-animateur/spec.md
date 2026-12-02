# Interface animateur — Specification

## Purpose

Fournir à l'animateur une page dédiée (`/animateur/`), distincte de la page joueur, pensée
comme une régie (tableau de bord ordinateur/tablette) regroupant tous les contrôles de la
partie et une vision temps réel complète : lobby, chrono, classement des buzz, scores.

## Requirements

### Requirement: Page régie séparée de la page joueur

The host UI SHALL be served as its own page at `/animateur/` (`public/animateur/index.html`)
with its own script and stylesheet; the player page SHALL contain no host control nor any link
to the host page. The legacy URL `/#/animateur` SHALL redirect to `/animateur/`. The layout
SHALL be a dashboard: a main column (round control with large chrono, buzz ranking) and a side
column (players & scores, game settings), stacking on narrow screens. The page SHALL display
the player join URL (site root) so the host can share it.

#### Scenario: Ancienne URL animateur

- **WHEN** someone opens `/#/animateur`
- **THEN** the browser is redirected to `/animateur/`

### Requirement: Utilisable sur smartphone

The host page SHALL be usable one-handed on a smartphone (from 360 px wide), without
horizontal scrolling. Below 700 px wide: the header fits on one line (logo, round number,
phase, connection dot; the title is hidden below 420 px); the round actions (« Lancer la
manche N », « Pause » / « Reprendre la manche », « Passer sans attribuer de point ») are in a
bar fixed at the bottom of the screen, within thumb reach, so the chrono and the buzz list stay
visible above; each buzz row keeps the player's name visible and shows « +1 point » and « KO »
as large buttons on their own line; long names are truncated with an ellipsis. On touch
screens every button SHALL be at least 44 px high (and the « −1 » / « +1 » buttons 44 px wide).
Keyboard shortcuts are only mentioned in the hints on devices with a mouse. The page asks the
browser to keep the screen on during the game (Screen Wake Lock, when available).

### Requirement: Contrôles contextuels selon la phase

The round control SHALL only show the actions relevant to the current phase: in `idle` and
`ended`, a « Lancer la manche N » button (no track title/URL inputs); in `active`, a single
prominent « ⏸ Pause » button. There is no « Stop » button: a round is closed from the pause, by
awarding the point or skipping the round. A contextual hint SHALL tell the host what to do
next (launch, pause, award a point, mark a wrong answer, or skip). The Space key (outside
text inputs) SHALL start the round, pause it, or resume it. While the round is `ended` and no point was awarded, the « Lancer la
manche N » button (and the Space shortcut) SHALL be disabled, the hint SHALL explain that the
host must award the point or skip the round, and a « Passer sans attribuer de point » button
SHALL be shown next to it.

### Requirement: Pause de la manche

While the round is `active`, the page SHALL show a « ⏸ Pause » button (shortcut P or Space).
While `paused`, it SHALL show « ▶ Reprendre la manche » (shortcut P or Space),
« Passer sans attribuer de point », a frozen chrono highlighted as paused, and the buzz list
where each non-KO row shows two actions: « +1 point » (`award`) and « ✗ KO » (`markKo`, wrong
answer), with a hint explaining: right answer → « +1 point »; wrong answer → « KO » then
resume, the chrono continues, KO players stay blocked until the end of the round and the
others can buzz again. KO rows are struck through and tagged « Mauvaise réponse »; after the
resume, the KO players are recalled below the (cleared) buzz list.

### Requirement: Accès et configuration du lobby

The page SHALL ask for the host code first, then display: a control to set the expected
player count, and the live list of players (name, online/offline badge, « parti » tag for a
player who left and whose name can be taken over, score). The
expected-count input SHALL not go below the number of registered players and SHALL say so;
when the game is full, the « Réglages de la partie » card SHALL show, under the expected-count
control, a « partie complète » notice explaining that raising the count opens new places.

### Requirement: Saisie du nombre de joueurs attendus

The expected count SHALL be set with a stepper « − » [nombre] « + » with large touch targets
(at least 48 px), applied immediately on each tap (no « Définir » button). « − » SHALL be
disabled at the number of registered players (minimum 1) and « + » at 64. The number SHALL also
be editable with the numeric keyboard (`inputmode="numeric"`, font size ≥ 16 px so iOS does not
zoom), applied on Enter / « OK » or when leaving the field; an invalid or too low value is
refused with a toast and the field shows the current value again. When no count is set yet,
« + » starts from the number of registered players.

#### Scenario: Ouvrir une place depuis un smartphone

- **WHEN** 2 players are registered with 2 expected, and the host taps « + »
- **THEN** the count becomes 3 at once (player counter « 2 / 3 ») and a new player can join

### Requirement: Lien et QR code de connexion joueur

The « Réglages de la partie » card SHALL show the expected-count control (see « Saisie du
nombre de joueurs attendus ») and, below it, the text « Lien connexion joueur » as a link whose target is the game URL (the
player page, i.e. the régie URL without `animateur/`), with a QR code thumbnail of that same URL
facing it. The QR code SHALL be produced by `GET /qr.svg?url=<game URL>` (SVG, http(s) URLs only,
at most 300 characters, otherwise 400/422). Clicking the thumbnail SHALL open a modal with a
large QR code and the URL, to be scanned by the players; « Fermer », Escape or a click on the
backdrop close it.

#### Scenario: Les joueurs scannent le QR code

- **WHEN** the host opens the régie at `https://blindtest.example.fr/animateur/` and clicks the
  QR thumbnail
- **THEN** a large QR code encoding `https://blindtest.example.fr/` is shown, and the « Lien
  connexion joueur » link opens that same page

### Requirement: Contrôles de manche et chrono

The page SHALL provide: a start-round button (without track inputs), a large
chrono (`mm:ss.mmm`) driven by the server clock, the round number, a pause / resume button, a
skip-round button (`resetRound`, visible when the phase is `paused`, or `ended` with no point awarded)
and a reset-scores button, which requires the same modal double validation as « Nouvelle
partie ».

### Requirement: Nouvelle partie avec double validation

The page SHALL provide a « Nouvelle partie » button. Because it deletes all players and
scores, it SHALL require a double validation in an in-page modal dialog (HTML `<dialog>`
opened with `showModal()`, no native `confirm()`): a first click opens the modal, which blocks
the rest of the page, states that all players will be disconnected and scores lost, focuses
« Annuler » by default and shows a countdown; only a second explicit click on the confirm
button sends `{type:"newGame"}`. « Annuler », Escape, a click on the backdrop, or no
confirmation within 10 s close the modal without sending.

#### Scenario: Confirmation de la nouvelle partie

- **WHEN** the host clicks « Nouvelle partie » then « Confirmer »
- **THEN** the client sends `newGame` and the lobby, buzz list and scoreboard empty out

#### Scenario: Clic accidentel

- **WHEN** the host clicks « Nouvelle partie » then « Annuler » (or presses Escape, clicks the backdrop, or waits 10 s)
- **THEN** nothing is sent and the game continues unchanged

### Requirement: Classement des buzz en direct

The page SHALL list the current round's buzzes in arrival order: rank, player name, server
timestamp (`hh:mm:ss.mmm`) and delta in ms from the first buzz. When the phase is `ended` and
no point was awarded yet, each non-KO row SHALL show a « +1 point » button that sends
`{type:"award", playerId}` for that player; the awarded row is then highlighted.

#### Scenario: Désignation du gagnant

- **WHEN** the round is `ended`, buzzes ranked 1..5 are displayed, and the host clicks « +1 point » on rank 1
- **THEN** the client sends `award` for rank 1 and the scoreboard updates everywhere

### Requirement: Tableau des scores en continu

The page SHALL render a single « Joueurs » table merging lobby and live `scoreboard` (rank,
name, online status, score), sorted as received from the server, with a « en ligne / attendus »
counter. Players who joined after the last `scoreboard` message SHALL appear immediately (the
table merges the lobby into the scoreboard). Each row SHALL offer discreet « −1 » and « +1 »
buttons sending `adjustScore`, usable at any time; « −1 » is disabled when the score is 0.
While the host is adjusting scores, the row order SHALL stay frozen (scores and ranks update
live) so that the buttons never move under the pointer: the table is re-sorted 2.5 s after the
last adjustment, or when the mouse leaves the table.

#### Scenario: Deux −1 de suite sur la même ligne

- **WHEN** Bob and Léa both have 2 points, Bob is on the first row, and the host clicks « −1 »
  twice at the same place on Bob's row
- **THEN** Bob loses 2 points, Léa keeps hers, and the table re-sorts afterwards

### Requirement: Déconnexion de la régie

The header SHALL show a « Déconnecter » button (power icon only on small screens). Clicking it
sends `{type:"logout"}`, forgets the stored host code and returns to the login screen with an
information message; the régie is then free for another host. The game itself is unaffected.

#### Scenario: Passer la main à un autre animateur

- **WHEN** the host clicks « Déconnecter »
- **THEN** the login screen shows « la régie est libre pour un autre animateur » and another
  device can open the régie with the code, finding the game where it was left

### Requirement: Déconnexion automatique après inactivité

The page SHALL track host activity (pointer, touch, keyboard, wheel, scroll). After 10 minutes
without activity it SHALL open a warning modal with a live countdown to the logout and two
buttons, « Se déconnecter » and « Rester connecté » (also Escape or a click on the backdrop).
After 15 minutes without activity the host SHALL be logged out as with the button, with a
message saying it was automatic. Elapsed time is computed from the clock, so a page that was
asleep or throttled logs out immediately on wake-up if the delay has passed.

#### Scenario: Avertissement puis maintien

- **WHEN** the host has not touched the régie for 10 minutes
- **THEN** the warning shows « Déconnexion dans 5:00 » counting down, and « Rester connecté »
  closes it and restarts the 15-minute delay

#### Scenario: Déconnexion automatique

- **WHEN** 15 minutes pass without activity
- **THEN** the régie is released and the login screen explains the automatic logout

### Requirement: Retrait d'un joueur avec confirmation

Each row of the players table SHALL have a « ✕ » button (after « −1 » / « +1 ») to remove the
player. It opens the same confirmation modal as « Nouvelle partie » (Annuler focused, Escape,
backdrop click or 10 s without answer cancel) titled « Retirer <nom> de la partie ? », stating
that the place is freed and, if any, that the points are lost. Confirming sends
`removePlayer`; a toast confirms the removal.

#### Scenario: Retirer un joueur parti

- **WHEN** the host clicks « ✕ » on Léa's row then « Retirer le joueur »
- **THEN** Léa disappears from the table and the player count drops by one

### Requirement: Prendre la main

When the login is refused with `host_taken`, the login screen SHALL explain that a régie is open
on another device and show a « Prendre la main » button. It opens the confirmation modal
(« Prendre la main ? », the other régie will be disconnected, the game continues); confirming
sends `hello` with the typed code and `force: true`. On `hostReplaced` or `error/host_replaced`
the page SHALL forget the stored code and session and show the login screen with « Un autre
animateur a pris la main sur un autre appareil. », without trying to reopen the régie.

### Requirement: Indicateur de connexion et reconnexion auto

The page SHALL display the WebSocket status (connecté / reconnexion…) and SHALL reconnect
automatically with exponential backoff, re-sending `hello` with the host code and its régie
`session`.
