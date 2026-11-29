// net.js — wrapper WebSocket + estimation de l'offset d'horloge serveur.
// L'horloge serveur est la seule source de vérité ; le client n'estime son offset
// que pour afficher le chrono : offset = s - c - rtt/2 (meilleur échantillon, RTT minimal).

export class Net {
  constructor() {
    this.ws = null;
    this.handlers = new Map(); // type -> Set<fn>
    this.offset = 0;
    this.bestRtt = Infinity;
    this.onopen = null;
    this.onclose = null;
    this._pingTimer = null;
  }

  connect() {
    const proto = location.protocol === 'https:' ? 'wss://' : 'ws://';
    this.ws = new WebSocket(proto + location.host + '/ws');
    this.ws.onopen = () => {
      this._startPingSync();
      if (this.onopen) this.onopen();
    };
    this.ws.onclose = () => {
      this._stopPingSync();
      if (this.onclose) this.onclose();
    };
    this.ws.onmessage = (ev) => {
      let msg;
      try {
        msg = JSON.parse(ev.data);
      } catch {
        return;
      }
      if (msg.type === 'pong') {
        this._onPong(msg);
        return;
      }
      const set = this.handlers.get(msg.type);
      if (set) for (const fn of set) fn(msg);
    };
  }

  on(type, fn) {
    if (!this.handlers.has(type)) this.handlers.set(type, new Set());
    this.handlers.get(type).add(fn);
  }

  send(obj) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(obj));
    }
  }

  close() {
    this._stopPingSync();
    if (this.ws) this.ws.close();
  }

  serverNow() {
    return Date.now() + this.offset;
  }

  _startPingSync() {
    this.send({ type: 'ping', c: Date.now() });
    this._pingTimer = setInterval(() => this.send({ type: 'ping', c: Date.now() }), 5000);
  }

  _stopPingSync() {
    if (this._pingTimer) clearInterval(this._pingTimer);
    this._pingTimer = null;
  }

  _onPong(msg) {
    const rtt = Date.now() - msg.c;
    if (rtt >= 0 && rtt < this.bestRtt) {
      this.bestRtt = rtt;
      this.offset = msg.s - msg.c - rtt / 2;
    }
  }
}
