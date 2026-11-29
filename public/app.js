// app.js — client WebSocket, rendu, chrono (vanilla JS, modules ES, zéro build).
// Routes : #/animateur (host) et #/joueur (player). UI en français.

import { Net } from './net.js';

const TOKEN_KEY = 'blindtest.token';
const CODE_KEY = 'blindtest.hostCode';
const NAME_KEY = 'blindtest.name';

const $ = (sel) => document.querySelector(sel);

const net = new Net();

const state = {
  route: 'home',
  role: null, // "host" | "player" (après welcome)
  id: null,
  token: localStorage.getItem(TOKEN_KEY),
  hostCode: sessionStorage.getItem(CODE_KEY) || '',
  phase: 'idle',
  round: 0,
  startedAt: null,
  endedAt: null,
  track: null,
  awarded: false,
  buzzes: [],
  scoreboard: [],
  lobby: { expected: 0, players: [] },
  buzzed: false,
  myBuzzAt: null,
  awardedPlayerId: null,
};

// ----- helpers -------------------------------------------------------------

const pad = (n, w = 2) => String(n).padStart(w, '0');

function fmtChrono(ms) {
  ms = Math.floor(ms); // l'offset d'horloge (rtt/2) peut être fractionnaire
  const m = Math.floor(ms / 60000);
  const s = Math.floor(ms / 1000) % 60;
  const milli = ms % 1000;
  return `${pad(m)}:${pad(s)}.${pad(milli, 3)}`;
}

function fmtClock(at) {
  const d = new Date(at);
  return `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}.${pad(d.getMilliseconds(), 3)}`;
}

let toastTimer = null;
function toast(text) {
  const el = $('#toast');
  el.textContent = text;
  el.hidden = false;
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, 4000);
}

function setConnStatus(ok) {
  const el = $('#conn-status');
  el.textContent = ok ? 'connecté' : 'reconnexion…';
  el.className = 'badge ' + (ok ? 'badge-on' : 'badge-off');
}

// ----- routage -------------------------------------------------------------

function route() {
  const h = location.hash;
  state.route = h === '#/animateur' ? 'host' : h === '#/joueur' ? 'player' : 'home';
  $('#view-home').hidden = state.route !== 'home';
  $('#view-host').hidden = state.route !== 'host';
  $('#view-player').hidden = state.route !== 'player';
  render();
}

// ----- connexion / reconnexion ---------------------------------------------

let backoff = 1000;

function connect() {
  net.onopen = () => {
    backoff = 1000;
    setConnStatus(true);
    // Reconnexion transparente : on renvoie hello avec les identifiants connus.
    if (state.route === 'host') {
      if (state.hostCode) net.send({ type: 'hello', role: 'host', code: state.hostCode });
    } else if (state.token) {
      // Le nom accompagne le token : si le serveur ne connaît plus le token (redémarrage
      // sans snapshot), il traite le hello comme une première connexion avec ce nom.
      const name = localStorage.getItem(NAME_KEY) || undefined;
      net.send({ type: 'hello', role: 'player', token: state.token, name });
    }
  };
  net.onclose = () => {
    setConnStatus(false);
    setTimeout(connect, backoff); // backoff exponentiel, plafonné à 30 s
    backoff = Math.min(30000, backoff * 2);
  };
  net.connect();
}

// ----- messages serveur ----------------------------------------------------

function applyState(s) {
  state.phase = s.phase;
  state.round = s.round;
  state.startedAt = s.startedAt;
  state.endedAt = s.endedAt;
  state.track = s.track;
  state.awarded = s.awarded;
  state.buzzes = s.buzzes || [];
  state.scoreboard = s.scoreboard || [];
  state.lobby = s.lobby || { expected: 0, players: [] };
  // Reconnexion en pleine manche : on retrouve son propre buzz dans la liste serveur.
  const mine = state.buzzes.find((b) => b.playerId === state.id);
  state.buzzed = !!mine;
  state.myBuzzAt = mine ? mine.at : null;
  if (s.phase === 'active') state.awardedPlayerId = null;
  render();
}

net.on('welcome', (msg) => {
  state.role = msg.role;
  if (msg.role === 'player') {
    state.id = msg.id;
    state.token = msg.token;
    localStorage.setItem(TOKEN_KEY, msg.token);
    const name = msg.state.lobby.players.find((p) => p.id === msg.id)?.name || '';
    localStorage.setItem(NAME_KEY, name);
    $('#player-login').hidden = true;
    $('#player-panel').hidden = false;
    $('#player-name-label').textContent = name;
  } else {
    $('#host-login').hidden = true;
    $('#host-panel').hidden = false;
  }
  applyState(msg.state);
});

net.on('error', (msg) => {
  toast(msg.message || msg.code);
  if (msg.code === 'name_taken' && state.route === 'player') {
    $('#player-login').hidden = false;
    $('#player-panel').hidden = true;
    const el = $('#player-login-msg');
    el.textContent = 'Ce nom est déjà pris, choisis-en un autre.';
    el.hidden = false;
  }
  if (msg.code === 'host_taken' && state.route === 'host' && state.role === 'host') {
    // Reconnexion : l'ancienne connexion animateur n'est pas encore détectée morte
    // (≤ 45 s). On retente jusqu'à libération du rôle.
    setTimeout(() => net.send({ type: 'hello', role: 'host', code: state.hostCode }), 5000);
  }
  if (msg.code === 'bad_code' && state.route === 'host') {
    $('#host-login').hidden = false;
    $('#host-panel').hidden = true;
    const el = $('#host-login-error');
    el.textContent = 'Code animateur incorrect.';
    el.hidden = false;
  }
});

net.on('lobby', (msg) => {
  state.lobby = { expected: msg.expected, players: msg.players };
  render();
});

net.on('round', (msg) => {
  state.phase = msg.phase;
  state.round = msg.round;
  if (msg.phase === 'active') {
    state.startedAt = msg.startedAt;
    state.endedAt = null;
    state.track = msg.track || null;
    state.awarded = false;
    state.buzzed = false;
    state.myBuzzAt = null;
    state.awardedPlayerId = null;
  }
  if (msg.phase === 'ended') {
    state.endedAt = msg.endedAt;
  }
  if (msg.phase === 'idle') {
    state.startedAt = null;
    state.endedAt = null;
    state.buzzes = [];
    state.awarded = false;
    state.buzzed = false;
    state.myBuzzAt = null;
    state.awardedPlayerId = null;
  }
  render();
});

net.on('buzz', (msg) => {
  state.buzzes = [...state.buzzes, { playerId: msg.playerId, name: msg.name, at: msg.at, seq: msg.seq }]
    .sort((a, b) => a.at - b.at || a.seq - b.seq);
  if (msg.playerId === state.id) {
    state.buzzed = true;
    state.myBuzzAt = msg.at;
  }
  render();
});

net.on('buzzes', (msg) => {
  state.buzzes = msg.list;
  render();
});

net.on('scoreboard', (msg) => {
  state.scoreboard = msg.scores;
  render();
});

net.on('gameReset', () => {
  // Fin de partie imposée par l'animateur : le token est supprimé, plus de reconnexion auto avec.
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(NAME_KEY);
  state.token = null;
  state.role = null;
  state.id = null;
  state.phase = 'idle';
  state.buzzes = [];
  state.scoreboard = [];
  state.lobby = { expected: 0, players: [] };
  if (state.route === 'player') {
    $('#player-panel').hidden = true;
    $('#player-login').hidden = false;
    const el = $('#player-login-msg');
    el.textContent = "L'animateur a lancé une nouvelle partie";
    el.hidden = false;
  }
  render();
});

// ----- rendu ---------------------------------------------------------------

function render() {
  renderChronoText();
  if (state.route === 'host') renderHost();
  if (state.route === 'player') renderPlayer();
}

function renderChronoText() {
  let t = null;
  if (state.phase === 'active' && state.startedAt != null) {
    t = Math.max(0, net.serverNow() - state.startedAt);
  } else if (state.phase === 'ended' && state.startedAt != null && state.endedAt != null) {
    t = Math.max(0, state.endedAt - state.startedAt);
  }
  const txt = t == null ? '00:00.000' : fmtChrono(t);
  $('#host-chrono').textContent = txt;
  $('#player-chrono').textContent = txt;
  $('#host-round').textContent = state.round > 0 ? String(state.round) : '–';
  $('#player-round').textContent = state.round > 0 ? String(state.round) : '–';
}

// Rafraîchissement du chrono au moins toutes les 100 ms (50 ms ici).
setInterval(renderChronoText, 50);

function renderHost() {
  if ($('#host-panel').hidden) return;
  $('#expected-label').textContent = state.lobby.expected > 0
    ? `Nombre de joueurs attendus : ${state.lobby.expected}`
    : "Nombre de joueurs attendus : non défini";

  const ul = $('#players-list');
  ul.innerHTML = '';
  for (const p of state.lobby.players) {
    const li = document.createElement('li');
    const name = document.createElement('span');
    name.textContent = p.name;
    const right = document.createElement('span');
    const tag = document.createElement('span');
    tag.className = 'tag ' + (p.online ? 'tag-on' : 'tag-off');
    tag.textContent = p.online ? 'en ligne' : 'hors ligne';
    right.append(tag, document.createTextNode(` ${p.score} pt`));
    li.append(name, right);
    ul.append(li);
  }

  $('#skip-round-btn').hidden = state.phase !== 'ended';
  $('#host-track').textContent = state.track && (state.track.title || state.track.url)
    ? [state.track.title, state.track.url].filter(Boolean).join(' — ')
    : '';

  renderBuzzList();
  renderScoreboard();
}

function renderBuzzList() {
  const ol = $('#buzz-list');
  ol.innerHTML = '';
  $('#buzz-empty').hidden = state.buzzes.length > 0;
  const first = state.buzzes.length ? state.buzzes[0].at : 0;
  state.buzzes.forEach((b, i) => {
    const li = document.createElement('li');
    const clickable = state.phase === 'ended' && !state.awarded && state.awardedPlayerId == null;
    if (clickable) li.className = 'clickable';
    if (state.awardedPlayerId === b.playerId) {
      li.classList.add('awarded');
    }
    const rank = document.createElement('span');
    rank.className = 'rank';
    rank.textContent = String(i + 1);
    const name = document.createElement('span');
    name.className = 'name';
    name.textContent = b.name;
    const at = document.createElement('span');
    at.className = 'at';
    at.textContent = fmtClock(b.at);
    const delta = document.createElement('span');
    delta.className = 'delta';
    delta.textContent = `+${b.at - first} ms`;
    li.append(rank, name, at, delta);
    if (clickable) {
      li.addEventListener('click', () => {
        net.send({ type: 'award', playerId: b.playerId });
        state.awardedPlayerId = b.playerId; // en attente de confirmation serveur
        renderBuzzList();
      });
    }
    ol.append(li);
  });
}

function renderScoreboard() {
  const tb = $('#scoreboard-body');
  tb.innerHTML = '';
  for (const s of state.scoreboard) {
    const tr = document.createElement('tr');
    const name = document.createElement('td');
    name.textContent = s.name;
    const score = document.createElement('td');
    score.textContent = String(s.score);
    const st = document.createElement('td');
    const tag = document.createElement('span');
    tag.className = 'tag ' + (s.online ? 'tag-on' : 'tag-off');
    tag.textContent = s.online ? 'en ligne' : 'hors ligne';
    st.append(tag);
    tr.append(name, score, st);
    tb.append(tr);
  }
}

function renderPlayer() {
  if ($('#player-panel').hidden) return;
  const status = $('#player-status');
  if (state.phase === 'active') status.textContent = 'Manche en cours — à vos buzzers !';
  else if (state.phase === 'ended') status.textContent = 'Manche terminée.';
  else status.textContent = 'En attente du morceau…';

  const buzzer = $('#buzzer');
  const canBuzz = state.phase === 'active' && !state.buzzed && state.role === 'player';
  buzzer.disabled = !canBuzz;
  buzzer.classList.toggle('buzzed', state.buzzed);
  buzzer.textContent = state.buzzed ? 'BUZZÉ !' : 'BUZZER';

  const mine = state.scoreboard.find((s) => s.playerId === state.id);
  $('#player-score').textContent = mine ? String(mine.score) : '0';
  $('#player-buzz-time').textContent = state.myBuzzAt != null
    ? `Ton buzz : ${fmtClock(state.myBuzzAt)} (serveur)`
    : '';
}

// ----- actions -------------------------------------------------------------

$('#host-login').addEventListener('submit', (ev) => {
  ev.preventDefault();
  state.hostCode = $('#host-code').value;
  sessionStorage.setItem(CODE_KEY, state.hostCode);
  net.send({ type: 'hello', role: 'host', code: state.hostCode });
});

$('#player-login').addEventListener('submit', (ev) => {
  ev.preventDefault();
  const name = $('#player-name').value.trim();
  if (name.length < 2 || name.length > 24) {
    const el = $('#player-login-msg');
    el.textContent = 'Le nom doit faire entre 2 et 24 caractères.';
    el.hidden = false;
    return;
  }
  net.send({ type: 'hello', role: 'player', name });
});

$('#expected-btn').addEventListener('click', () => {
  const count = parseInt($('#expected-input').value, 10);
  net.send({ type: 'setExpectedPlayers', count });
});

$('#start-round-btn').addEventListener('click', () => {
  const title = $('#track-title').value.trim();
  const url = $('#track-url').value.trim();
  const msg = { type: 'startRound' };
  if (title || url) msg.track = { title: title || undefined, url: url || undefined };
  net.send(msg);
});

$('#end-round-btn').addEventListener('click', () => net.send({ type: 'endRound' }));
$('#skip-round-btn').addEventListener('click', () => net.send({ type: 'resetRound' }));
$('#reset-scores-btn').addEventListener('click', () => net.send({ type: 'resetScores' }));

// Nouvelle partie : double validation dans la page (pas de confirm() natif),
// annulable ou auto-annulée après 10 s.
let newGameTimer = null;
$('#new-game-btn').addEventListener('click', () => {
  const box = $('#new-game-confirm');
  box.hidden = false;
  if (newGameTimer) clearTimeout(newGameTimer);
  newGameTimer = setTimeout(() => { box.hidden = true; }, 10000);
});
$('#new-game-cancel-btn').addEventListener('click', () => {
  $('#new-game-confirm').hidden = true;
  if (newGameTimer) clearTimeout(newGameTimer);
});
$('#new-game-confirm-btn').addEventListener('click', () => {
  $('#new-game-confirm').hidden = true;
  if (newGameTimer) clearTimeout(newGameTimer);
  net.send({ type: 'newGame' });
});

$('#buzzer').addEventListener('click', () => {
  // Envoi immédiat, sans confirmation ni debounce.
  net.send({ type: 'buzz' });
  state.buzzed = true; // désactivation locale immédiate ; le serveur confirmera
  renderPlayer();
});

// ----- démarrage -----------------------------------------------------------

window.addEventListener('hashchange', route);
route();
connect();
