// player.js — page joueur (/) : inscription par nom, gros buzzer plein écran.

import { Net } from './net.js';
import {
  $, ptsLabel, fmtChrono, fmtClock, toast, connectLoop, createGameState, applyServerState,
  bindGameMessages, elapsed, keepScreenOn, allScores, standing, standingLabel,
} from './common.js';

const TOKEN_KEY = 'blindtest.token';
const NAME_KEY = 'blindtest.name';

const net = new Net();
const state = {
  ...createGameState(),
  token: localStorage.getItem(TOKEN_KEY),
  name: localStorage.getItem(NAME_KEY) || '',
  buzzed: false, // désactivation locale immédiate, avant confirmation serveur
};

// ----- écrans --------------------------------------------------------------

function showJoin(message, { info = false } = {}) {
  $('#join').hidden = false;
  $('#game').hidden = true;
  const el = $('#join-msg');
  el.textContent = message || '';
  el.hidden = !message;
  el.classList.toggle('info', info);
  if (state.name) $('#player-name').value = state.name;
}

function showGame() {
  $('#join').hidden = true;
  $('#game').hidden = false;
  keepScreenOn.wanted = true;
  keepScreenOn();
  $('#me-name').textContent = state.name;
}

// ----- rendu ---------------------------------------------------------------

function myBuzz() {
  return state.buzzes.find((b) => b.playerId === state.id) || null;
}

function render(event, msg) {
  if ($('#game').hidden) return;
  const mine = myBuzz();
  const buzzed = state.buzzed || !!mine;
  const rank = mine ? state.buzzes.indexOf(mine) + 1 : null;
  const isKo = state.ko.some((k) => k.playerId === state.id);
  const KO_TEXT = 'Mauvaise réponse, vous rejouerez à la prochaine manche';

  let mode = 'idle';
  if (state.phase === 'active') mode = isKo ? 'ko' : buzzed ? 'buzzed' : 'active';
  // KO : message affiché dès le clic de l'animateur, pendant la pause comme après.
  else if (state.phase === 'paused') mode = isKo ? 'ko' : 'paused';
  else if (state.phase === 'ended') mode = 'ended';
  document.body.className = `player is-${mode}`;

  $('#round').textContent = state.round > 0 ? String(state.round) : '–';

  const status = $('#status');
  const label = $('#buzzer-label');
  if (mode === 'active') {
    status.textContent = 'À vos buzzers\u00a0!';
    label.textContent = 'BUZZ';
  } else if (mode === 'ko') {
    // Mis KO par l'animateur pendant la pause : bloqué jusqu'à la fin de la manche.
    status.textContent = KO_TEXT;
    label.textContent = 'KO';
  } else if (mode === 'buzzed') {
    status.textContent = rank ? `Buzz enregistré — ${ordinal(rank)}` : 'Buzz envoyé…';
    label.textContent = rank ? ordinal(rank) : '✓';
  } else if (mode === 'paused') {
    status.textContent = mine
      ? `En pause — ton buzz : ${ordinal(rank)}`
      : state.buzzes.length ? 'En pause — l\'animateur écoute une réponse' : 'Manche en pause';
    label.textContent = 'PAUSE';
  } else if (mode === 'ended') {
    if (state.winner) {
      status.textContent = state.winner.playerId === state.id
        ? 'Tu gagnes le point\u00a0!'
        : `Point pour ${state.winner.name}`;
    } else {
      status.textContent = isKo ? KO_TEXT
        : mine ? `Manche terminée — tu étais ${ordinal(rank)}` : 'Manche terminée';
    }
    label.textContent = 'STOP';
  } else {
    status.textContent = 'En attente du morceau…';
    label.textContent = 'Attends…';
  }

  label.classList.toggle('small', label.textContent.length > 5);

  const buzzer = $('#buzzer');
  buzzer.disabled = !(state.phase === 'active' && !buzzed && !isKo && state.role === 'player');

  $('#buzz-info').textContent = mine ? `Ton buzz : ${fmtClock(mine.at)}` : '';

  const scores = allScores(state);
  const me = scores.find((s) => s.playerId === state.id);
  const score = me ? me.score : 0;
  $('#score').textContent = String(score);
  $('#score-label').textContent = ptsLabel(score);
  // Classement : affiché seulement une fois qu'au moins un point a été attribué.
  const place = standing(scores, state.id);
  $('#rank').hidden = !place;
  $('#rank').textContent = place ? standingLabel(place) : '';
  if (event === 'pointAwarded') announcePoint(msg);

  renderChrono();
}

function ordinal(n) {
  return n === 1 ? '1er' : `${n}e`;
}

function renderChrono() {
  const t = elapsed(state, net);
  $('#chrono').textContent = t == null ? '00:00.000' : fmtChrono(t);
}
setInterval(renderChrono, 50);

// Annonce plein écran du gagnant du point, montrée à tous les joueurs.
let flashTimer = null;
function announcePoint(msg) {
  const el = $('#point-flash');
  const me = msg.playerId === state.id;
  el.classList.toggle('mine', me);
  $('#point-flash-title').textContent = me ? '+1 point\u00a0!' : `Point pour ${msg.name}`;
  $('#point-flash-sub').textContent = me ? 'Bravo, bonne réponse\u00a0!' : 'Bonne réponse\u00a0!';
  el.hidden = false;
  if (flashTimer) clearTimeout(flashTimer);
  flashTimer = setTimeout(() => { el.hidden = true; }, 3500);
  if (navigator.vibrate) navigator.vibrate([60, 40, 60]);
}

// ----- messages serveur ----------------------------------------------------

bindGameMessages(net, state, (event, msg) => {
  if (event === 'playerRemoved' && msg.playerId === state.id) {
    leaveGame("L'animateur t'a retiré de la partie. Tu peux la rejoindre à nouveau s'il reste une place.");
    return;
  }
  // Nouvelle manche ou retour en attente : buzzer réarmé (pas sur pause / reprise).
  if (event === 'round' && (msg.phase === 'idle' || (msg.phase === 'active' && !msg.resumed))) {
    state.buzzed = false;
  }
  // Reprise après pause : on se fie à la liste du serveur. Un buzz envoyé au moment même de
  // la pause a été ignoré par le serveur et ne doit pas bloquer le buzzer pour la manche.
  if (event === 'round' && msg.phase === 'active' && msg.resumed) {
    state.buzzed = state.buzzes.some((b) => b.playerId === state.id);
  }
  if (event === 'buzz' && msg.playerId === state.id) state.buzzed = true;
  render(event, msg);
});

net.on('welcome', (msg) => {
  if (msg.role !== 'player') return;
  state.role = 'player';
  state.id = msg.id;
  state.token = msg.token;
  localStorage.setItem(TOKEN_KEY, msg.token);
  state.name = msg.state.lobby.players.find((p) => p.id === msg.id)?.name || state.name;
  localStorage.setItem(NAME_KEY, state.name);
  applyServerState(state, msg.state);
  state.buzzed = !!myBuzz();
  showGame();
  render();
});

net.on('error', (msg) => {
  if (msg.code === 'name_taken') {
    showJoin('Ce nom est déjà pris, choisis-en un autre.');
    $('#player-name').select();
    return;
  }
  if (msg.code === 'removed') {
    // Retiré pendant qu'on était hors ligne : l'ancien token n'est plus valable.
    leaveGame("L'animateur t'a retiré de la partie. Tu peux la rejoindre à nouveau s'il reste une place.");
    return;
  }
  if (msg.code === 'lobby_full') {
    // Token éventuellement obsolète (serveur redémarré sans snapshot) : on repart du formulaire.
    localStorage.removeItem(TOKEN_KEY);
    state.token = null;
    showJoin(`${msg.message || 'La partie est complète.'} Demande à l'animateur d'ajouter une place.`);
    return;
  }
  if (msg.code === 'bad_message' && !$('#join').hidden) {
    showJoin(msg.message || 'Nom invalide.');
    return;
  }
  toast(msg.message || msg.code);
});

// Sortie de la partie (nouvelle partie ou joueur retiré) : plus de reconnexion auto avec
// l'ancien token, retour au formulaire d'inscription avec un message.
function leaveGame(message, opts) {
  localStorage.removeItem(TOKEN_KEY);
  state.token = null;
  state.role = null;
  state.id = null;
  Object.assign(state, createGameState(), { buzzed: false });
  document.body.className = 'player is-idle';
  $('#point-flash').hidden = true;
  if (leaveDialog.open) leaveDialog.close();
  showJoin(message, opts);
}

net.on('gameReset', () => leaveGame("L'animateur a lancé une nouvelle partie"));

// ----- actions -------------------------------------------------------------

// Quitter la partie : le serveur garde la place et le score, et libère le nom.
const leaveDialog = $('#leave-dialog');
$('#leave-btn').addEventListener('click', () => leaveDialog.showModal());
$('#leave-no').addEventListener('click', () => leaveDialog.close());
leaveDialog.addEventListener('click', (ev) => { if (ev.target === leaveDialog) leaveDialog.close(); });
$('#leave-yes').addEventListener('click', () => {
  if (!net.ws || net.ws.readyState !== WebSocket.OPEN) {
    // Hors ligne, le serveur ne saurait pas que le nom est libéré : on reste dans la partie.
    leaveDialog.close();
    toast('Pas de connexion : réessaie dans un instant.');
    return;
  }
  net.send({ type: 'leave' });
  leaveGame('Tu as quitté la partie. Rejoins-la avec le même nom pour retrouver ton score.', { info: true });
});

$('#join-form').addEventListener('submit', (ev) => {
  ev.preventDefault();
  const name = $('#player-name').value.trim();
  if (name.length < 2 || name.length > 24) {
    showJoin('Le nom doit faire entre 2 et 24 caractères.');
    return;
  }
  state.name = name;
  net.send({ type: 'hello', role: 'player', name });
});

function buzz(ev) {
  if (ev) ev.preventDefault();
  if ($('#buzzer').disabled) return;
  // Envoi immédiat, sans confirmation ni debounce.
  net.send({ type: 'buzz' });
  state.buzzed = true;
  if (navigator.vibrate) navigator.vibrate(40);
  render();
}
// pointerdown : réagit dès le contact (pas d'attente du relâchement comme click).
$('#buzzer').addEventListener('pointerdown', buzz);
// Clavier (Espace / Entrée) : accessible et pratique sur ordinateur.
document.addEventListener('keydown', (ev) => {
  if (leaveDialog.open) return;
  if ((ev.code === 'Space' || ev.code === 'Enter') && !$('#game').hidden && !ev.repeat) buzz(ev);
});

// ----- démarrage -----------------------------------------------------------

if (state.token) {
  showGame(); // reconnexion transparente : pas de formulaire si un token est connu
  render();
} else {
  showJoin();
}

connectLoop(net, () => {
  if (state.token) {
    // Le nom accompagne le token : si le serveur ne le connaît plus (redémarrage sans
    // snapshot), il traite le hello comme une première connexion avec ce nom.
    net.send({ type: 'hello', role: 'player', token: state.token, name: state.name || undefined });
  }
});
