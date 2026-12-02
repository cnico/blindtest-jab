// host.js — page animateur (/animateur/) : régie de la partie.

import { Net } from './net.js';
import {
  $, fmtChrono, fmtClock, toast, connectLoop, createGameState, applyServerState,
  bindGameMessages, elapsed, keepScreenOn, releaseScreen, allScores,
} from './common.js';

const CODE_KEY = 'blindtest.hostCode';
// Session de régie donnée par le serveur : permet de reprendre sa place dès la reconnexion.
const SESSION_KEY = 'blindtest.hostSession';

const net = new Net();
const state = {
  ...createGameState(),
  hostCode: sessionStorage.getItem(CODE_KEY) || '',
  awardedPlayerId: null, // gagnant : désigné localement, puis confirmé par `pointAwarded`
};

// Appareil avec souris / clavier (ordinateur) : on y mentionne les raccourcis clavier.
const HAS_KEYBOARD = window.matchMedia('(hover: hover) and (pointer: fine)').matches;

const PHASE_LABEL = { idle: 'En attente', active: 'En cours', paused: 'En pause', ended: 'Terminée' };

// ----- écrans --------------------------------------------------------------

function showLogin(error, { info = false, takeover = false } = {}) {
  $('#takeover-btn').hidden = !takeover;
  $('#login').hidden = false;
  $('#panel').hidden = true;
  const el = $('#login-error');
  el.textContent = error || '';
  el.hidden = !error;
  el.classList.toggle('info', info);
}

function showPanel() {
  $('#login').hidden = true;
  $('#panel').hidden = false;
  keepScreenOn.wanted = true;
  keepScreenOn();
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

  // Raccourcis clavier mentionnés seulement sur un appareil avec souris (pas sur smartphone).
  const key = (k) => (HAS_KEYBOARD ? ` (${k})` : '');
  let hint = '';
  if (state.phase === 'idle') {
    hint = state.round === 0
      ? `Lance le morceau dans la salle puis la manche${key('Espace')}.`
      : `Prépare le morceau suivant puis lance la manche${key('Espace')}.`;
  } else if (active) {
    hint = `Les joueurs peuvent buzzer. Pause${key('P ou Espace')} pour écouter une réponse.`;
  } else if (paused) {
    hint = state.buzzes.length
      ? 'Bonne réponse : « +1 point ». Mauvaise : « KO ». Puis reprends : seuls les KO restent bloqués.'
      : `Reprends la manche${key('P ou Espace')} : le chrono repart où il s'était arrêté.`;
  } else if (state.phase === 'ended') {
    if (state.awarded) {
      const w = state.winner?.name || (state.awardedPlayerId && nameOf(state.awardedPlayerId));
      hint = w ? `Point attribué à ${w}.` : 'Point attribué.';
    } else if (state.buzzes.length) {
      hint = 'Donne le point dans la liste des buzz ou passe la manche.';
    } else {
      hint = 'Personne n\'a buzzé : passe la manche pour lancer la suivante.';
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

  const canAward = (state.phase === 'ended' || state.phase === 'paused')
    && !state.awarded && state.awardedPlayerId == null;
  const canKo = state.phase === 'paused' && !state.awarded && state.awardedPlayerId == null;
  const isKo = (id) => state.ko.some((k) => k.playerId === id);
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

    if (isKo(b.playerId)) {
      li.classList.add('ko');
      li.append(el('span', 'ko-tag', '✗ Mauvaise réponse'));
    } else if (canAward) {
      const actions = el('span', 'row-actions');
      const plus = el('button', 'btn btn-award', '+1 point');
      plus.type = 'button';
      plus.addEventListener('click', () => award(b.playerId));
      actions.append(plus);
      if (canKo) {
        const ko = el('button', 'btn btn-ko', '✗ KO');
        ko.type = 'button';
        ko.title = 'Mauvaise réponse : bloqué jusqu\'à la fin de la manche';
        ko.addEventListener('click', () => net.send({ type: 'markKo', playerId: b.playerId }));
        actions.append(ko);
      }
      li.append(actions);
    } else if (state.awardedPlayerId === b.playerId) {
      li.append(el('span', 'won', '✓ +1'));
    }
    ol.append(li);
  });

  // Joueurs KO dont le buzz a été effacé à la reprise : rappel sous la liste.
  const hiddenKo = state.ko.filter((k) => !state.buzzes.some((b) => b.playerId === k.playerId));
  const koList = $('#ko-list');
  koList.hidden = hiddenKo.length === 0;
  koList.textContent = hiddenKo.length
    ? `Mauvaise réponse, bloqués jusqu'à la fin de la manche : ${hiddenKo.map((k) => k.name).join(', ')}`
    : '';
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

  const ranked = allScores(state); // scoreboard complété avec les joueurs arrivés depuis
  const rankById = new Map(ranked.map((s, i) => [s.playerId, i + 1]));
  // Pendant une correction de score, l'ordre des lignes est figé : sinon le tri déplacerait
  // les boutons −1 / +1 sous le pointeur et le clic suivant viserait un autre joueur.
  const rows = frozenOrder ? sortByFrozenOrder(ranked) : ranked;
  frozenOrder = frozenOrder ? rows.map((s) => s.playerId) : null;
  const onlineById = new Map(players.map((p) => [p.id, p.online]));
  const leftById = new Map(players.map((p) => [p.id, !!p.left]));
  const tb = $('#scores-body');
  tb.replaceChildren();
  $('#scores-empty').hidden = rows.length > 0;
  rows.forEach((s, i) => {
    const tr = document.createElement('tr');
    tr.dataset.playerId = s.playerId;
    const isOnline = onlineById.has(s.playerId) ? onlineById.get(s.playerId) : s.online;
    if (!isOnline) tr.classList.add('offline');
    const name = el('td', 'player');
    name.append(el('span', `dot ${isOnline ? 'dot-on' : 'dot-off'}`), el('span', '', s.name));
    name.title = isOnline ? 'en ligne' : 'hors ligne';
    if (leftById.get(s.playerId)) {
      // Parti volontairement : quelqu'un qui rejoint avec ce nom reprend la place et le score.
      name.append(el('span', 'left-tag', 'parti'));
      name.title = 'a quitté la partie : le nom peut être repris (avec son score)';
    }
    // Correction manuelle du score, possible à tout moment de la partie.
    const adj = el('td', 'adj');
    const minus = el('button', 'btn btn-adj', '−1');
    minus.type = 'button';
    minus.disabled = s.score <= 0;
    minus.title = `Retirer un point à ${s.name}`;
    minus.setAttribute('aria-label', minus.title);
    minus.addEventListener('click', () => adjustScore(s.playerId, -1));
    const plus = el('button', 'btn btn-adj', '+1');
    plus.type = 'button';
    plus.title = `Ajouter un point à ${s.name}`;
    plus.setAttribute('aria-label', plus.title);
    plus.addEventListener('click', () => adjustScore(s.playerId, 1));
    // Retrait du joueur (libère sa place), après confirmation dans la fenêtre modale.
    const remove = el('button', 'btn btn-adj btn-remove', '✕');
    remove.type = 'button';
    remove.title = `Retirer ${s.name} de la partie`;
    remove.setAttribute('aria-label', remove.title);
    remove.addEventListener('click', () => askRemovePlayer(s.playerId, s.name, s.score));
    adj.append(minus, plus, remove);
    tr.append(el('td', 'pos tabular', String(rankById.get(s.playerId) ?? i + 1)), name, el('td', 'num tabular', String(s.score)), adj);
    tb.append(tr);
  });

  const input = $('#expected-input');
  if (document.activeElement !== input) input.value = state.lobby.expected > 0 ? state.lobby.expected : '';
  const base = state.lobby.expected || players.length;
  $('#expected-minus').disabled = base <= minExpected();
  $('#expected-plus').disabled = base >= MAX_EXPECTED;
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

bindGameMessages(net, state, (event, msg) => {
  if (event === 'playerRemoved') toast(`${msg.name} a été retiré de la partie.`);
  if (event === 'round' && state.phase !== 'ended') state.awardedPlayerId = null;
  if (event === 'pointAwarded') state.awardedPlayerId = state.winner.playerId;
  render();
});

net.on('welcome', (msg) => {
  if (msg.role !== 'host') return;
  state.role = 'host';
  if (msg.session) sessionStorage.setItem(SESSION_KEY, msg.session);
  applyServerState(state, msg.state);
  state.awardedPlayerId = state.winner ? state.winner.playerId : null; // reconnexion
  if ($('#panel').hidden) lastActivity = Date.now(); // ouverture de la régie (pas reconnexion)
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
    state.role = null;
    releaseScreen();
    showLogin(
      'Une régie animateur est déjà ouverte sur un autre appareil. Si tu en as perdu le contrôle, prends la main.',
      { takeover: true },
    );
    return;
  }
  if (msg.code === 'host_replaced') {
    // Cette page était la régie, mais un autre appareil a pris la main pendant la coupure.
    leaveRegie('Un autre animateur a pris la main sur un autre appareil.');
    return;
  }
  if (msg.code === 'already_awarded' || msg.code === 'not_ended') state.awardedPlayerId = null;
  if (msg.code === 'not_ended') state.awarded = false;
  toast(msg.message || msg.code);
  render();
});

net.on('gameReset', () => {}); // destiné aux joueurs ; la régie reçoit lobby/scoreboard vides

// ----- actions -------------------------------------------------------------

function adjustScore(playerId, delta) {
  freezeRowOrder();
  net.send({ type: 'adjustScore', playerId, delta });
}

// ----- ordre figé du tableau des joueurs pendant les corrections ----------

let frozenOrder = null; // [playerId] dans l'ordre affiché, ou null (tri normal)
let unfreezeTimer = null;
let mouseInTable = false;

function displayedOrder() {
  return [...document.querySelectorAll('#scores-body tr')].map((tr) => tr.dataset.playerId);
}

function sortByFrozenOrder(list) {
  const pos = new Map(frozenOrder.map((id, i) => [id, i]));
  const at = (s) => (pos.has(s.playerId) ? pos.get(s.playerId) : Infinity); // nouveaux à la fin
  return [...list].sort((a, b) => at(a) - at(b));
}

function freezeRowOrder() {
  if (!frozenOrder) frozenOrder = displayedOrder();
  scheduleUnfreeze(2500); // tri rétabli 2,5 s après la dernière correction
}

function scheduleUnfreeze(delay) {
  clearTimeout(unfreezeTimer);
  unfreezeTimer = setTimeout(() => {
    if (mouseInTable) return; // souris encore sur le tableau : on attend qu'elle en sorte
    frozenOrder = null;
    renderPlayers();
  }, delay);
}

// À la souris : le tableau reste figé tant que le pointeur est dessus.
$('#scores-table').addEventListener('pointerenter', (ev) => {
  if (ev.pointerType === 'mouse') mouseInTable = true;
});
$('#scores-table').addEventListener('pointerleave', (ev) => {
  if (ev.pointerType !== 'mouse') return;
  mouseInTable = false;
  if (frozenOrder) scheduleUnfreeze(600);
});

function startRound() {
  net.send({ type: 'startRound' });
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
  sendHello();
});

$('#start-btn').addEventListener('click', startRound);
$('#pause-btn').addEventListener('click', () => net.send({ type: 'pauseRound' }));
$('#resume-btn').addEventListener('click', () => net.send({ type: 'resumeRound' }));
$('#skip-inline').addEventListener('click', () => net.send({ type: 'resetRound' }));

// Nombre de joueurs attendus : appliqué dès le tap sur − / +, ou à la validation de la saisie.
const MAX_EXPECTED = 64;
function minExpected() {
  return Math.max(1, state.lobby.players.length); // jamais sous le nombre d'inscrits
}
function setExpected(count) {
  if (!(count >= 1 && count <= MAX_EXPECTED)) {
    toast(`Le nombre de joueurs attendus doit être entre 1 et ${MAX_EXPECTED}.`);
  } else if (count < state.lobby.players.length) {
    toast(`Impossible de descendre sous ${state.lobby.players.length} : des joueurs sont déjà inscrits.`);
  } else if (count !== state.lobby.expected) {
    net.send({ type: 'setExpectedPlayers', count });
    state.lobby = { ...state.lobby, expected: count }; // affichage immédiat, confirmé par `lobby`
  }
  renderPlayers();
}
function stepExpected(delta) {
  // Non défini : on part du nombre d'inscrits (+ ouvre une place, − est sans effet).
  const base = state.lobby.expected || state.lobby.players.length;
  setExpected(Math.min(MAX_EXPECTED, Math.max(minExpected(), base + delta)));
}
$('#expected-minus').addEventListener('click', () => stepExpected(-1));
$('#expected-plus').addEventListener('click', () => stepExpected(1));
const expectedInput = $('#expected-input');
expectedInput.addEventListener('focus', () => expectedInput.select());
// Sortie du champ : affiche la valeur réellement retenue (saisie refusée = valeur précédente).
expectedInput.addEventListener('blur', () => setTimeout(renderPlayers, 0));
expectedInput.addEventListener('change', () => {
  const raw = expectedInput.value.trim();
  if (raw === '') { renderPlayers(); return; } // champ vidé : on revient à la valeur actuelle
  setExpected(/^\d+$/.test(raw) ? Number(raw) : NaN);
});
$('#expected-form').addEventListener('submit', (ev) => {
  ev.preventDefault();
  expectedInput.blur(); // déclenche `change` (Entrée / « OK » du clavier mobile)
});

// Raccourcis (hors saisie dans un champ) :
//   Espace : lancer la manche, la mettre en pause, ou la reprendre ;
//   P      : mettre en pause / reprendre.
document.addEventListener('keydown', (ev) => {
  if (!['Space', 'KeyP'].includes(ev.code) || ev.repeat || $('#panel').hidden) return;
  if (dialog.open || idleDialog.open || qrDialog.open) return;
  const t = ev.target;
  if (t instanceof HTMLInputElement || (ev.code === 'Space' && t instanceof HTMLButtonElement)) return;
  ev.preventDefault();
  if (state.phase === 'paused') net.send({ type: 'resumeRound' });
  else if (state.phase === 'active') net.send({ type: 'pauseRound' });
  else if (ev.code === 'Space' && !$('#start-btn').disabled) startRound();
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
  title: 'Lancer une nouvelle partie\u00a0?',
  text: 'Tous les joueurs seront déconnectés et les scores perdus. Le nombre de joueurs attendus est conservé.',
  label: 'Nouvelle partie',
  action: () => net.send({ type: 'newGame' }),
}));
$('#reset-scores-btn').addEventListener('click', () => askConfirm({
  title: 'Remettre les scores à zéro\u00a0?',
  text: 'Tous les scores repartent à 0 et la partie repart à la manche 1 (une manche en cours est annulée). Les joueurs restent connectés.',
  label: 'Remettre à zéro',
  action: () => net.send({ type: 'resetScores' }),
}));
function askRemovePlayer(playerId, name, score) {
  const pts = score > 0 ? ` Ses ${score}\u00a0${score > 1 ? 'points sont perdus' : 'point est perdu'}.` : '';
  askConfirm({
    title: `Retirer ${name} de la partie\u00a0?`,
    text: `Sa connexion est coupée et sa place se libère : un autre joueur pourra rejoindre la partie.${pts}`,
    label: 'Retirer le joueur',
    action: () => net.send({ type: 'removePlayer', playerId }),
  });
}
$('#confirm-yes').addEventListener('click', () => {
  const action = pending;
  closeConfirm();
  if (action) action();
});
$('#confirm-no').addEventListener('click', closeConfirm);
dialog.addEventListener('close', closeConfirm); // Échap
dialog.addEventListener('click', (ev) => { if (ev.target === dialog) closeConfirm(); }); // fond

// ----- déconnexion : bouton et inactivité ------------------------------------

// Quitter la régie la libère (le serveur retire le rôle animateur) ; la partie continue.
// Le code mémorisé est oublié : il faudra le ressaisir pour rouvrir la régie.
function logout(message) {
  net.send({ type: 'logout' }); // hors ligne : la régie est libérée à la coupure du WebSocket
  leaveRegie(message);
}

// Retour à l'écran de connexion en oubliant code et session : la page ne tentera plus
// de rouvrir la régie d'elle-même (évite que deux appareils se la reprennent en boucle).
function leaveRegie(message) {
  closeIdleWarning();
  if (qrDialog.open) qrDialog.close();
  closeConfirm();
  sessionStorage.removeItem(CODE_KEY);
  sessionStorage.removeItem(SESSION_KEY);
  state.hostCode = '';
  state.role = null;
  $('#host-code').value = '';
  releaseScreen();
  showLogin(message, { info: true });
}

// Un autre appareil a pris la main (ou cette régie a été rouverte dans un autre onglet).
net.on('hostReplaced', () => leaveRegie('Un autre animateur a pris la main sur un autre appareil.'));

// « Prendre la main » : reprise forcée de la régie, après confirmation, avec le code saisi.
$('#takeover-btn').addEventListener('click', () => {
  const code = $('#host-code').value || state.hostCode;
  askConfirm({
    title: 'Prendre la main\u00a0?',
    text: "La régie ouverte sur l'autre appareil sera déconnectée. La partie continue telle quelle (joueurs, scores, manche en cours).",
    label: 'Prendre la main',
    action: () => {
      state.hostCode = code;
      sessionStorage.setItem(CODE_KEY, code);
      net.send({ type: 'hello', role: 'host', code, force: true });
    },
  });
});

$('#logout-btn').addEventListener('click', () => {
  logout('Tu es déconnecté : la régie est libre pour un autre animateur.');
});

net.on('loggedOut', () => {}); // accusé de réception du serveur, rien de plus à faire

// Inactivité : avertissement au bout de 10 min, déconnexion automatique au bout de 15 min.
// Toute interaction avec la page (souris, toucher, clavier, défilement) compte comme activité.
const IDLE_WARN_MS = 10 * 60 * 1000;
const IDLE_LOGOUT_MS = 15 * 60 * 1000;
const idleDialog = $('#idle');
let lastActivity = Date.now();

function markActivity() {
  // Fenêtre d'avertissement ouverte : seul « Rester connecté » relance le compteur.
  if (!idleDialog.open) lastActivity = Date.now();
}
for (const type of ['pointerdown', 'pointermove', 'keydown', 'wheel', 'touchstart', 'scroll']) {
  document.addEventListener(type, markActivity, { capture: true, passive: true });
}

function checkIdle() {
  if (state.role !== 'host' || $('#panel').hidden) return;
  // Calcul sur l'horloge (pas sur un compte de ticks) : juste même si l'onglet a été mis en
  // veille ou ralenti par le navigateur ; au réveil, la déconnexion est immédiate si due.
  const idle = Date.now() - lastActivity;
  if (idle >= IDLE_LOGOUT_MS) {
    logout('Tu as été déconnecté automatiquement après 15 minutes sans activité. La régie est libre.');
    return;
  }
  if (idle >= IDLE_WARN_MS) {
    if (!idleDialog.open) {
      closeConfirm();
      if (qrDialog.open) qrDialog.close();
      idleDialog.showModal();
      $('#idle-stay').focus();
    }
    const left = Math.ceil((IDLE_LOGOUT_MS - idle) / 1000);
    $('#idle-timer').textContent =
      `Déconnexion dans ${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}`;
  }
}
setInterval(checkIdle, 1000);
document.addEventListener('visibilitychange', checkIdle);

function closeIdleWarning() {
  if (idleDialog.open) idleDialog.close();
}
function stayConnected() {
  closeIdleWarning();
  lastActivity = Date.now();
}
$('#idle-stay').addEventListener('click', stayConnected);
$('#idle-logout').addEventListener('click', () => {
  logout('Tu es déconnecté : la régie est libre pour un autre animateur.');
});
// Échap ou clic sur le fond : l'animateur est bien là, il reste connecté.
idleDialog.addEventListener('cancel', (ev) => { ev.preventDefault(); stayConnected(); });
idleDialog.addEventListener('click', (ev) => { if (ev.target === idleDialog) stayConnected(); });

// ----- démarrage -----------------------------------------------------------

// Adresse de la partie (page joueur) : affichée, liée et encodée dans le QR code.
const GAME_URL = new URL('../', location.href).href;
const QR_SRC = `../qr.svg?url=${encodeURIComponent(GAME_URL)}`;
$('#join-link').href = GAME_URL;
$('#join-link').title = GAME_URL;
$('#qr-thumb-img').src = QR_SRC;

const qrDialog = $('#qr-dialog');
$('#qr-thumb').addEventListener('click', () => {
  $('#qr-big-img').src = QR_SRC;
  $('#qr-url').href = GAME_URL;
  $('#qr-url').textContent = GAME_URL;
  qrDialog.showModal();
});
$('#qr-close').addEventListener('click', () => qrDialog.close());
qrDialog.addEventListener('click', (ev) => { if (ev.target === qrDialog) qrDialog.close(); });
if (state.hostCode) $('#host-code').value = state.hostCode;
showLogin();

function sendHello() {
  const session = sessionStorage.getItem(SESSION_KEY) || undefined;
  net.send({ type: 'hello', role: 'host', code: state.hostCode, session });
}

connectLoop(net, () => {
  if (state.hostCode) sendHello();
});
