"""Backend FastAPI : endpoint WebSocket /ws, healthcheck GET /healthz, statique public/ (dev).

Config par variables d'environnement : PORT (défaut 3000, honoré par le CMD shell du
Dockerfile) et HOST_CODE (code d'accès animateur ; non défini = accès ouvert, dev only).
"""

import asyncio
import contextlib
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from . import protocol
from .game import Game, GameError, now_ms
from .snapshot import Snapshot

HEARTBEAT_INTERVAL_S = 15  # ping toutes les 15 s
HEARTBEAT_TIMEOUT_MS = 45_000  # déconnecté après 45 s sans aucune trame


def host_code() -> str | None:
    """HOST_CODE configuré ; None = accès animateur ouvert (développement uniquement)."""
    return os.environ.get("HOST_CODE") or None


game = Game()


class Connection:
    def __init__(self, ws: WebSocket):
        self.ws = ws
        self.role: str | None = None  # None | "host" | "player"
        self.player_id: str | None = None
        self.last_seen = now_ms()
        self.closed = False  # on_disconnect déjà traité (heartbeat puis fin de receive)


class ConnectionManager:
    def __init__(self) -> None:
        self.connections: set[Connection] = set()
        self.host: Connection | None = None
        self.lock = asyncio.Lock()

    def add(self, conn: Connection) -> None:
        self.connections.add(conn)

    def remove(self, conn: Connection) -> None:
        self.connections.discard(conn)
        if self.host is conn:
            self.host = None

    async def send_to(self, conn: Connection, message: dict) -> None:
        await conn.ws.send_text(json.dumps(message, ensure_ascii=False))

    async def broadcast(self, message: dict, exclude: Connection | None = None) -> None:
        payload = json.dumps(message, ensure_ascii=False)
        for conn in list(self.connections):
            if conn is exclude:
                continue
            try:
                await conn.ws.send_text(payload)
            except Exception:
                self.remove(conn)

    async def broadcast_players(self, message: dict) -> None:
        payload = json.dumps(message, ensure_ascii=False)
        for conn in list(self.connections):
            if conn.role == "player":
                try:
                    await conn.ws.send_text(payload)
                except Exception:
                    self.remove(conn)

    async def close_players(self) -> None:
        for conn in list(self.connections):
            if conn.role == "player":
                with contextlib.suppress(Exception):
                    await conn.ws.send_text(json.dumps(protocol.game_reset(), ensure_ascii=False))
                with contextlib.suppress(Exception):
                    await conn.ws.close()
                self.remove(conn)
                player = game.players.get(conn.player_id or "")
                if player is not None:
                    player.online = False


manager = ConnectionManager()


async def sweep_stale(now: int) -> None:
    """Coupe les connexions sans aucune trame depuis 45 s (sockets half-ouvertes)."""
    for conn in list(manager.connections):
        if now - conn.last_seen > HEARTBEAT_TIMEOUT_MS:
            with contextlib.suppress(Exception):
                await conn.ws.close()
            await on_disconnect(conn)


async def heartbeat_loop() -> None:
    """Sweep toutes les 15 s.

    Le ping protocole WebSocket est envoyé par uvicorn (--ws-ping-interval 15, cf.
    Dockerfile) : l'ASGI ne permet pas à l'app d'en émettre. Les clients envoient un ping
    JSON toutes les 5 s (synchro horloge), ce qui rafraîchit last_seen.
    """
    while True:
        await asyncio.sleep(HEARTBEAT_INTERVAL_S)
        await sweep_stale(now_ms())


@asynccontextmanager
async def lifespan(app: FastAPI):
    snapshot = Snapshot(os.environ.get("SNAPSHOT_PATH", "data/state.json"))
    snapshot.load_into(game)
    app.state.snapshot = snapshot
    task = asyncio.create_task(heartbeat_loop())
    try:
        yield
    finally:
        task.cancel()
        with contextlib.suppress(Exception):
            snapshot.save(game)  # snapshot aussi à l'arrêt (SIGTERM -> arrêt gracieux)


app = FastAPI(title="Blind Test JAB", lifespan=lifespan)


@app.get("/healthz")
async def healthz() -> dict:
    return {"status": "ok"}


def snapshot() -> Snapshot:
    return app.state.snapshot


async def on_disconnect(conn: Connection) -> None:
    """Joueur parti : offline dans le lobby (score conservé) ; host parti : rôle libéré."""
    if conn.closed:
        return
    conn.closed = True
    manager.remove(conn)
    if conn.role == "player" and conn.player_id in game.players:
        if any(c.player_id == conn.player_id for c in manager.connections):
            return  # déjà reconnecté sur une autre connexion : reste en ligne
        game.players[conn.player_id].online = False
        await manager.broadcast(game.lobby())
        snapshot().schedule(game)
    elif conn.role == "host":
        manager.host = None


async def handle_hello(conn: Connection, msg: protocol.HelloMessage) -> None:
    if msg.role == "host":
        code = host_code()
        if code is not None and msg.code != code:
            await manager.send_to(conn, protocol.error("bad_code", "Code animateur incorrect."))
            return
        if manager.host is not None and manager.host is not conn:
            err = protocol.error("host_taken", "Un animateur est déjà connecté.")
            await manager.send_to(conn, err)
            return
        conn.role = "host"
        manager.host = conn
        await manager.send_to(conn, protocol.welcome("host", game.state()))
        return

    # role == "player"
    try:
        player, _reconnected = game.hello_player(msg.name, msg.token)
    except GameError as exc:
        await manager.send_to(conn, protocol.error(exc.code, exc.message))
        return
    conn.role = "player"
    conn.player_id = player.id
    await manager.send_to(
        conn, protocol.welcome("player", game.state(), player_id=player.id, token=player.token)
    )
    await manager.broadcast(game.lobby())
    snapshot().schedule(game)


async def handle_message(conn: Connection, raw: str, received_at: int | None = None) -> None:
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        data = None
    if not isinstance(data, dict) or "type" not in data:
        err = protocol.error("bad_message", "Trame JSON invalide ou sans champ type.")
        await manager.send_to(conn, err)
        return
    try:
        msg = protocol.ClientMessage.model_validate(data).root
    except ValidationError:
        await manager.send_to(conn, protocol.error("bad_message", "Message invalide."))
        return

    async with manager.lock:
        if isinstance(msg, protocol.HelloMessage):
            await handle_hello(conn, msg)
            return
        if isinstance(msg, protocol.PingMessage):
            await manager.send_to(conn, protocol.pong(msg.c, now_ms()))
            return
        if isinstance(msg, protocol.BuzzMessage):
            # Buzz hors manche active ou doublon : ignoré sans erreur.
            if conn.role == "player" and conn.player_id in game.players:
                buzz = game.buzz(game.players[conn.player_id], received_at)
                if buzz is not None:
                    await manager.broadcast(buzz)
            return
        if msg.type in protocol.HOST_ONLY_TYPES:
            if conn.role != "host":
                await manager.send_to(conn, protocol.error("forbidden", "Réservé à l'animateur."))
                return
            try:
                await handle_host_message(conn, msg)
            except GameError as exc:
                await manager.send_to(conn, protocol.error(exc.code, exc.message))


async def handle_host_message(conn: Connection, msg: object) -> None:
    if isinstance(msg, protocol.SetExpectedPlayersMessage):
        game.set_expected(msg.count)
        await manager.broadcast(game.lobby())
        snapshot().schedule(game)
    elif isinstance(msg, protocol.StartRoundMessage):
        round_msg = game.start_round(msg.track.model_dump() if msg.track else None)
        await manager.broadcast(round_msg)
        await manager.broadcast(protocol.buzzes_message(list(game.buzzes)))
        snapshot().schedule(game)
    elif isinstance(msg, protocol.EndRoundMessage):
        round_msg = game.end_round()
        await manager.broadcast(round_msg)
        await manager.broadcast(protocol.buzzes_message(list(game.buzzes)))
    elif isinstance(msg, protocol.PauseRoundMessage):
        await manager.broadcast(game.pause_round())
    elif isinstance(msg, protocol.ResumeRoundMessage):
        await manager.broadcast(game.resume_round())
    elif isinstance(msg, protocol.MarkKoMessage):
        await manager.broadcast(game.mark_ko(msg.playerId))
    elif isinstance(msg, protocol.ResetRoundMessage):
        round_msg = game.reset_round()
        await manager.broadcast(round_msg)
        await manager.broadcast(protocol.buzzes_message([]))
    elif isinstance(msg, protocol.AwardMessage):
        round_msg = game.award(msg.playerId)
        if round_msg is not None:  # point attribué pendant la pause : la manche se termine
            await manager.broadcast(round_msg)
            await manager.broadcast(protocol.buzzes_message(list(game.buzzes)))
        if game.winner is not None:
            await manager.broadcast(protocol.point_awarded(game.round, game.winner))
        await manager.broadcast(game.scoreboard())
        await manager.broadcast(game.lobby())
        snapshot().schedule(game)
    elif isinstance(msg, protocol.AdjustScoreMessage):
        game.adjust_score(msg.playerId, msg.delta)
        await manager.broadcast(game.scoreboard())
        await manager.broadcast(game.lobby())
        snapshot().schedule(game)
    elif isinstance(msg, protocol.ResetScoresMessage):
        await manager.broadcast(game.reset_scores())  # retour à la manche 1 (idle, round 0)
        await manager.broadcast(protocol.buzzes_message([]))
        await manager.broadcast(game.scoreboard())
        await manager.broadcast(game.lobby())
        snapshot().schedule(game)
    elif isinstance(msg, protocol.NewGameMessage):
        game.new_game()
        await manager.close_players()  # gameReset + fermeture des connexions joueurs
        await manager.broadcast({"type": "round", "phase": "idle", "round": 0})
        await manager.broadcast(game.lobby())
        await manager.broadcast(game.scoreboard())
        snapshot().save(game)  # le snapshot est écrasé immédiatement


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    conn = Connection(ws)
    manager.add(conn)
    try:
        while True:
            raw = await ws.receive_text()
            conn.last_seen = now_ms()  # horodatage à la réception, avant le verrou
            await handle_message(conn, raw, conn.last_seen)
    except WebSocketDisconnect:
        pass
    finally:
        await on_disconnect(conn)


# En développement local, l'app sert aussi la full page statique public/ (en production,
# c'est nginx qui la sert et ne proxifie que /ws vers ce conteneur).
class RevalidatedStaticFiles(StaticFiles):
    """Statique avec `Cache-Control: no-cache` : le navigateur revalide chaque fichier (304 si
    inchangé) au lieu de garder une ancienne version de la page ou des scripts en cache."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


public_dir = Path(__file__).resolve().parent.parent / "public"
if public_dir.is_dir():
    app.mount("/", RevalidatedStaticFiles(directory=public_dir, html=True), name="static")
