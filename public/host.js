// host.js — page animateur (/animateur/) : régie de la partie.

import { Net } from './net.js';
import {
  $, fmtChrono, fmtClock, toast, connectLoop, createGameState, applyServerState,
  bindGameMessages, elapsed,
} from './common.js';

const CODE_KEY = 'blindtest.hostCode';

const net = new Net();
const state = {
  ...createGameState(),
  hostCode: sessionStorage.getItem(CODE_KEY) || '',
  awardedPlayerId: null, // gagnant : désigné localement, puis confirmé par `pointAwarded`
};

const PHASE_LABEL = { idle: 'En attente', active: 'En cours', paused: 'En pause', ended: 'Terminée' };

// ----- écrans --------------------------------------------------------------

function showLogin(error) {
  $('#login').hidden = false;
  $('#panel').hidden = true;
  const el = $('#login-error');
  el.textContent = error || '';
  el.hidden = !error;
}

function showPanel() {
  $('#login').hidden = true;
  $('#panel').hidden = false;
}

// ----- rendu ---------------------------------------------------------------

function render() {
  if ($('#panel').hidden) return;
  document.body.dataset.phase = state.phase;
  $('#round').textContent = state.round > 0 ? String(state.round) : '–';
  const phase = $('#phase');
  phase.textContent = PHASE_LABEL[state.phase] || state.phase;
  phase.className = `phase phase-${state.phase}`;
  renderRound();
  renderBuzzes();
  renderPlayers();
  renderChrono();
}

function renderRound() {
  const active = state.phase === 'active';
  const paused = state.phase === 'paused';
  $('#next-controls').hidden = active || paused;
  $('#live-controls').hidden = !(active || paused);
  $('#pause-btn').hidden = !active;
  $('#resume-btn').hidden = !paused;
  $('#start-btn').textContent = `▶ Lancer la manche ${state.round + 1}`;
  // Manche terminée non soldée : il faut attribuer le point ou la passer avant la suivante.
  const blocked = state.phase === 'ended' && !state.awarded;
  $('#start-btn').disabled = blocked;
  $('#skip-inline').hidden = !(blocked || paused);

  const track = state.track && (state.track.title || state.track.url)
    ? [state.track.title, state.track.url].filter(Boolean).join(' — ')
    : '';
  const np = $('#now-playing');
  np.textContent = track ? `♪ ${track}` : '';
  np.hidden = !track || state.phase === 'idle';

  let hint = '';
  if (state.phase === 'idle') {
    hint = state.round === 0
      ? 'Lance le morceau dans la salle puis clique sur « Lancer la manche » (raccourci : Espace).'
      : 'Prépare le morceau suivant puis lance la manche (raccourci : Espace).';
  } else if (active) {
    hint = 'Les joueurs peuvent buzzer. Pause (P) pour écouter une réponse, Stop (Espace) pour terminer.';
  } else if (paused) {
    hint = state.buzzes.length
      ? 'Joueurs bloqués. Bonne réponse : donne le point dans la liste. Mauvaise réponse : reprends la manche (P ou Espace), le chrono continue.'
      : 'Joueurs bloqués. Reprends la manche (P ou Espace) : le chrono continue là où il s\'était arrêté.';
  } else if (state.phase === 'ended') {
    if (state.awarded) {
      const w = state.winner?.name || (state.awardedPlayerId && nameOf(state.awardedPlayerId));
      hint = w ? `Point attribué à ${w}. Tu peux lancer la manche suivante.` : 'Point attribué. Tu peux lancer la manche suivante.';
    } else if (state.buzzes.length) {
      hint = 'Pour lancer la manche suivante, donne le point au joueur qui a la bonne réponse (liste ci-dessous) ou passe la manche.';
    } else {
      hint = 'Personne n\'a buzzé : passe la manche pour pouvoir lancer la suivante.';
    }
  }
  $('#round-hint').textContent = hint;
}

function nameOf(playerId) {
  return state.lobby.players.find((p) => p.id === playerId)?.name
    || state.buzzes.find((b) => b.playerId === playerId)?.name
    || null;
}

function renderBuzzes() {
  const ol = $('#buzz-list');
  ol.replaceChildren();
  $('#buzz-empty').hidden = state.buzzes.length > 0;
  $('#buzz-empty').textContent = state.phase === 'active'
    ? 'En attente des buzz…'
    : 'Aucun buzz pour le moment.';
  $('#skip-btn').hidden = !((state.phase === 'ended' || state.phase === 'paused') && !state.awarded);

  const canAward = (state.phase === 'ended' || state.phase === 'paused')
    && !state.awarded && state.awardedPlayerId == null;
  const first = state.buzzes.length ? state.buzzes[0].at : 0;
  state.buzzes.forEach((b, i) => {
    const li = document.createElement('li');
    if (i === 0) li.classList.add('first');
    if (state.awardedPlayerId === b.playerId) li.classList.add('awarded');

    const rank = el('span', 'rank', String(i + 1));
    const who = el('span', 'who');
    who.append(el('span', 'name', b.name), el('span', 'at tabular', fmtClock(b.at)));
    const delta = el('span', 'delta tabular', i === 0 ? 'premier' : `+${b.at - first} ms`);
    li.append(rank, who, delta);

    if (canAward) {
      const btn = el('button', 'btn btn-award', '+1 point');
      btn.type = 'button';
      li.classList.add('clickable');
      li.addEventListener('click', () => award(b.playerId)); // ligne entière cliquable
      li.append(btn);
    } else if (state.awardedPlayerId === b.playerId) {
      li.append(el('span', 'won', '✓ +1'));
    }
    ol.append(li);
  });
}

function renderPlayers() {
  const players = state.lobby.players;
  const online = players.filter((p) => p.online).length;
  $('#player-count').textContent = state.lobby.expected > 0
    ? `${online} / ${state.lobby.expected}`
    : String(online);
  const full = state.lobby.expected > 0 && players.length >= state.lobby.expected;
  $('#player-count').title = full
    ? 'Partie complète : augmente le nombre attendu pour ouvrir des places'
    : 'joueurs en ligne / attendus';
  $('#player-count').classList.toggle('full', full);
  $('#lobby-full').hidden = !full;
  $('#expected-help').textContent = players.length > 0
    ? `Minimum ${players.length} (joueurs inscrits). Au-delà du nombre attendu, les nouveaux joueurs sont refusés.`
    : 'Au-delà de ce nombre, les nouveaux joueurs sont refusés.';

  // Le scoreboard est trié par le serveur ; on le complète avec le lobby s'il est en retard.
  const rows = state.scoreboard.length ? state.scoreboard
    : players.map((p) => ({ playerId: p.id, name: p.name, score: p.score, online: p.online }));
  const onlineById = new Map(players.map((p) => [p.id, p.online]));
  const tb = $('#scores-body');
  tb.replaceChildren();
  $('#scores-empty').hidden = rows.length > 0;
  rows.forEach((s, i) => {
    const tr = document.createElement('tr');
    const isOnline = onlineById.has(s.playerId) ? onlineById.get(s.playerId) : s.online;
    if (!isOnline) tr.classList.add('offline');
    const name = el('td', 'player');
    name.append(el('span', `dot ${isOnline ? 'dot-on' : 'dot-off'}`), el('span', '', s.name));
    name.title = isOnline ? 'en ligne' : 'hors ligne';
    tr.append(el('td', 'pos tabular', String(i + 1)), name, el('td', 'num tabular', String(s.score)));
    tb.append(tr);
  });

  const input = $('#expected-input');
  input.min = String(Math.max(1, players.length));
  if (document.activeElement !== input) input.value = state.lobby.expected > 0 ? state.lobby.expected : '';
}

function renderChrono() {
  const t = elapsed(state, net);
  $('#chrono').textContent = t == null ? '00:00.000' : fmtChrono(t);
}
setInterval(renderChrono, 50);

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}

// ----- messages serveur ----------------------------------------------------

bindGameMessages(net, state, (event) => {
  if (event === 'round' && state.phase !== 'ended') state.awardedPlayerId = null;
  if (event === 'pointAwarded') state.awardedPlayerId = state.winner.playerId;
  render();
});

net.on('welcome', (msg) => {
  if (msg.role !== 'host') return;
  state.role = 'host';
  applyServerState(state, msg.state);
  state.awardedPlayerId = state.winner ? state.winner.playerId : null; // reconnexion
  showPanel();
  render();
});

net.on('error', (msg) => {
  if (msg.code === 'bad_code') {
    sessionStorage.removeItem(CODE_KEY);
    state.hostCode = '';
    showLogin('Code animateur incorrect.');
    $('#host-code').select();
    return;
  }
  if (msg.code === 'host_taken') {
    if (state.role === 'host') {
      // Reconnexion : l'ancienne connexion n'est pas encore détectée morte (≤ 45 s).
      setTimeout(() => net.send({ type: 'hello', role: 'host', code: state.hostCode }), 5000);
      toast('Reconnexion de la régie en cours…');
    } else {
      showLogin('Une régie animateur est déjà ouverte sur un autre appareil.');
    }
    return;
  }
  if (msg.code === 'already_awarded' || msg.code === 'not_ended') state.awardedPlayerId = null;
  if (msg.code === 'not_ended') state.awarded = false;
  toast(msg.message || msg.code);
  render();
});

net.on('gameReset', () => {}); // destiné aux joueurs ; la régie reçoit lobby/scoreboard vides

// ----- actions -------------------------------------------------------------

function startRound() {
  const title = $('#track-title').value.trim();
  const url = $('#track-url').value.trim();
  const msg = { type: 'startRound' };
  if (title || url) msg.track = { title: title || undefined, url: url || undefined };
  net.send(msg);
  $('#track-title').value = '';
  $('#track-url').value = '';
}

function award(playerId) {
  if (state.awardedPlayerId != null || state.awarded) return;
  net.send({ type: 'award', playerId });
  state.awardedPlayerId = playerId; // en attente de confirmation serveur (scoreboard)
  state.awarded = true;
  render();
}

$('#login-form').addEventListener('submit', (ev) => {
  ev.preventDefault();
  state.hostCode = $('#host-code').value;
  sessionStorage.setItem(CODE_KEY, state.hostCode);
  net.send({ type: 'hello', role: 'host', code: state.hostCode });
});

$('#start-btn').addEventListener('click', startRound);
$('#end-btn').addEventListener('click', () => net.send({ type: 'endRound' }));
$('#pause-btn').addEventListener('click', () => net.send({ type: 'pauseRound' }));
$('#resume-btn').addEventListener('click', () => net.send({ type: 'resumeRound' }));
$('#skip-btn').addEventListener('click', () => net.send({ type: 'resetRound' }));
$('#skip-inline').addEventListener('click', () => net.send({ type: 'resetRound' }));

$('#expected-form').addEventListener('submit', (ev) => {
  ev.preventDefault();
  const count = parseInt($('#expected-input').value, 10);
  if (!(count >= 1 && count <= 64)) {
    toast('Le nombre de joueurs attendus doit être entre 1 et 64.');
    return;
  }
  if (count < state.lobby.players.length) {
    toast(`Impossible de descendre sous ${state.lobby.players.length} : des joueurs sont déjà inscrits.`);
    $('#expected-input').value = state.lobby.expected || '';
    return;
  }
  net.send({ type: 'setExpectedPlayers', count });
  $('#expected-input').blur();
});

// Raccourcis (hors saisie dans un champ) :
//   Espace : lancer / terminer la manche, ou la reprendre si elle est en pause ;
//   P      : mettre en pause / reprendre.
document.addEventListener('keydown', (ev) => {
  if (!['Space', 'KeyP'].includes(ev.code) || ev.repeat || $('#panel').hidden || dialog.open) return;
  const t = ev.target;
  if (t instanceof HTMLInputElement || (ev.code === 'Space' && t instanceof HTMLButtonElement)) return;
  ev.preventDefault();
  if (state.phase === 'paused') net.send({ type: 'resumeRound' });
  else if (ev.code === 'KeyP') { if (state.phase === 'active') net.send({ type: 'pauseRound' }); }
  else if (state.phase === 'active') net.send({ type: 'endRound' });
  else if (!$('#start-btn').disabled) startRound();
});

// Actions destructrices : double validation dans une fenêtre modale (pas de confirm() natif).
// Annuler, Échap, un clic hors de la fenêtre ou 10 s sans réponse = rien n'est envoyé.
const CONFIRM_DELAY_S = 10;
const dialog = $('#confirm');
let pending = null;
let confirmTimer = null;
let confirmDeadline = 0;

function askConfirm({ title, text, action, label }) {
  pending = action;
  $('#confirm-title').textContent = title;
  $('#confirm-text').textContent = text;
  $('#confirm-yes').textContent = label;
  confirmDeadline = Date.now() + CONFIRM_DELAY_S * 1000;
  tickConfirm();
  if (confirmTimer) clearInterval(confirmTimer);
  confirmTimer = setInterval(tickConfirm, 250);
  dialog.showModal();
  $('#confirm-no').focus(); // le choix sûr par défaut
}
function tickConfirm() {
  const left = Math.ceil((confirmDeadline - Date.now()) / 1000);
  if (left <= 0) { closeConfirm(); return; }
  $('#confirm-timer').textContent = `Annulation automatique dans ${left} s`;
}
function closeConfirm() {
  pending = null;
  if (confirmTimer) clearInterval(confirmTimer);
  confirmTimer = null;
  if (dialog.open) dialog.close();
}
$('#new-game-btn').addEventListener('click', () => askConfirm({
  title: 'Lancer une nouvelle partie ?',
  text: 'Tous les joueurs seront déconnectés et les scores perdus. Le nombre de joueurs attendus est conservé.',
  label: 'Nouvelle partie',
  action: () => net.send({ type: 'newGame' }),
}));
$('#reset-scores-btn').addEventListener('click', () => askConfirm({
  title: 'Remettre les scores à zéro ?',
  text: 'Tous les scores repartent à 0. Les joueurs restent connectés et la manche en cours n\'est pas touchée.',
  label: 'Remettre à zéro',
  action: () => net.send({ type: 'resetScores' }),
}));
$('#confirm-yes').addEventListener('click', () => {
  const action = pending;
  closeConfirm();
  if (action) action();
});
$('#confirm-no').addEventListener('click', closeConfirm);
dialog.addEventListener('close', closeConfirm); // Échap
dialog.addEventListener('click', (ev) => { if (ev.target === dialog) closeConfirm(); }); // fond

// ----- démarrage -----------------------------------------------------------

$('#join-url').textContent = new URL('../', location.href).href;
if (state.hostCode) $('#host-code').value = state.hostCode;
showLogin();

connectLoop(net, () => {
  if (state.hostCode) net.send({ type: 'hello', role: 'host', code: state.hostCode });
});
