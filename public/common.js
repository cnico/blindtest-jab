// common.js — code partagé entre la page joueur (index.html) et la page animateur
// (animateur/index.html) : formats, toast, indicateur de connexion, reconnexion, état de jeu.

export const pad = (n, w = 2) => String(n).padStart(w, '0');

export const $ = (sel) => document.querySelector(sel);

export function fmtChrono(ms) {
  ms = Math.floor(ms); // l'offset d'horloge (rtt/2) peut être fractionnaire
  const m = Math.floor(ms / 60000);
  const s = Math.floor(ms / 1000) % 60;
  const milli = ms % 1000;
  return `${pad(m)}:${pad(s)}.${pad(milli, 3)}`;
}

export function fmtClock(at) {
  const d = new Date(at);
  return `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}.${pad(d.getMilliseconds(), 3)}`;
}

let toastTimer = null;
export function toast(text) {
  const el = $('#toast');
  if (!el) return;
  el.textContent = text;
  el.hidden = false;
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, 4000);
}

export function setConnStatus(ok) {
  for (const el of document.querySelectorAll('.conn')) {
    el.textContent = ok ? 'connecté' : 'reconnexion…';
    el.classList.toggle('conn-on', ok);
    el.classList.toggle('conn-off', !ok);
  }
}

/** Connexion WebSocket avec reconnexion auto (backoff exponentiel plafonné à 30 s). */
export function connectLoop(net, onOpen) {
  let backoff = 1000;
  const connect = () => {
    net.onopen = () => {
      backoff = 1000;
      setConnStatus(true);
      onOpen();
    };
    net.onclose = () => {
      setConnStatus(false);
      setTimeout(connect, backoff);
      backoff = Math.min(30000, backoff * 2);
    };
    net.connect();
  };
  connect();
}

/** État de partie commun, alimenté par les messages serveur. */
export function createGameState() {
  return {
    role: null,
    id: null,
    phase: 'idle',
    round: 0,
    startedAt: null,
    endedAt: null,
    pausedAt: null,
    track: null,
    awarded: false,
    winner: null, // {playerId, name} du point de la manche courante
    buzzes: [],
    scoreboard: [],
    lobby: { expected: 0, players: [] },
  };
}

export function applyServerState(state, s) {
  state.phase = s.phase;
  state.round = s.round;
  state.startedAt = s.startedAt;
  state.endedAt = s.endedAt;
  state.pausedAt = s.pausedAt ?? null;
  state.track = s.track;
  state.awarded = s.awarded;
  state.winner = s.winner || null;
  state.buzzes = s.buzzes || [];
  state.scoreboard = s.scoreboard || [];
  state.lobby = s.lobby || { expected: 0, players: [] };
}

/** Branche les handlers communs (lobby, round, buzz, buzzes, scoreboard) sur l'état. */
export function bindGameMessages(net, state, render) {
  net.on('lobby', (msg) => {
    state.lobby = { expected: msg.expected, players: msg.players };
    render();
  });
  net.on('round', (msg) => {
    state.phase = msg.phase;
    state.round = msg.round;
    state.pausedAt = null;
    if (msg.phase === 'active' && msg.resumed) {
      // Fin de pause : même manche, buzz conservés, chrono recalé (pause exclue).
      state.startedAt = msg.startedAt;
    } else if (msg.phase === 'active') {
      state.startedAt = msg.startedAt;
      state.endedAt = null;
      state.track = msg.track || null;
      state.awarded = false;
      state.winner = null;
      state.buzzes = [];
    } else if (msg.phase === 'paused') {
      state.startedAt = msg.startedAt;
      state.pausedAt = msg.pausedAt;
    } else if (msg.phase === 'ended') {
      state.endedAt = msg.endedAt;
    } else {
      state.startedAt = null;
      state.endedAt = null;
      state.buzzes = [];
      state.awarded = false;
      state.winner = null;
    }
    render('round', msg);
  });
  net.on('buzz', (msg) => {
    if (state.buzzes.some((b) => b.playerId === msg.playerId)) return;
    state.buzzes = [...state.buzzes, { playerId: msg.playerId, name: msg.name, at: msg.at, seq: msg.seq }]
      .sort((a, b) => a.at - b.at || a.seq - b.seq);
    render('buzz', msg);
  });
  net.on('buzzes', (msg) => {
    state.buzzes = msg.list;
    render();
  });
  net.on('pointAwarded', (msg) => {
    state.awarded = true;
    state.winner = { playerId: msg.playerId, name: msg.name };
    render('pointAwarded', msg);
  });
  net.on('scoreboard', (msg) => {
    state.scoreboard = msg.scores;
    render('scoreboard');
  });
}

/** Temps écoulé de la manche (ms) selon l'horloge serveur estimée, ou null. */
export function elapsed(state, net) {
  if (state.phase === 'active' && state.startedAt != null) {
    return Math.max(0, net.serverNow() - state.startedAt);
  }
  if (state.phase === 'paused' && state.startedAt != null && state.pausedAt != null) {
    return Math.max(0, state.pausedAt - state.startedAt); // chrono figé
  }
  if (state.phase === 'ended' && state.startedAt != null && state.endedAt != null) {
    return Math.max(0, state.endedAt - state.startedAt);
  }
  return null;
}
