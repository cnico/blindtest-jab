import contextlib
import os
import tempfile

# Configured avant tout import de app.main (lu au démarrage du lifespan / dynamiquement).
os.environ.setdefault("HOST_CODE", "1234")
os.environ.setdefault(
    "SNAPSHOT_PATH", os.path.join(tempfile.mkdtemp(prefix="blindtest-test-"), "state.json")
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    """TestClient neuf par test, avec état de jeu remis à zéro et snapshot vierge."""
    main.game.reset()
    main.manager.connections.clear()
    main.manager.host = None
    main.manager.host_session = None
    monkeypatch.setenv("SNAPSHOT_PATH", str(tmp_path / "state.json"))
    with TestClient(main.app) as c:
        c.ws_stack = contextlib.ExitStack()  # garde ouvertes les connexions ws des helpers
        yield c
        c.ws_stack.close()
    main.game.reset()
    main.manager.connections.clear()
    main.manager.host = None
    main.manager.host_session = None


def open_ws(client):
    """Ouvre une connexion /ws dont la fermeture est différée à la fin du test."""
    return client.ws_stack.enter_context(client.websocket_connect("/ws"))


@pytest.fixture
def host(client):
    ws = open_ws(client)
    ws.send_json({"type": "hello", "role": "host", "code": "1234"})
    msg = ws.receive_json()
    assert msg["type"] == "welcome" and msg["role"] == "host"
    return ws


def join_player(client, name, token=None):
    ws = open_ws(client)
    msg = {"type": "hello", "role": "player", "name": name}
    if token is not None:
        msg["token"] = token
    ws.send_json(msg)
    welcome = ws.receive_json()
    return ws, welcome


def drain_until(ws, type_, limit=20):
    """Reçoit jusqu'au message de type donné ; retourne tous les messages reçus."""
    seen = []
    for _ in range(limit):
        msg = ws.receive_json()
        seen.append(msg)
        if msg["type"] == type_:
            return seen
    raise AssertionError(f"message {type_!r} jamais reçu ; vu : {[m['type'] for m in seen]}")
