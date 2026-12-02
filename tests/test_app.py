"""Tests du protocole WebSocket /ws et de la machine de jeu (specs OpenSpec v2)."""

import json

import pytest
from starlette.websockets import WebSocketDisconnect

from app import main
from app.game import Game
from app.snapshot import Snapshot
from tests.conftest import drain_until, join_player, open_ws


def hello_host(ws, code="1234"):
    ws.send_json({"type": "hello", "role": "host", "code": code})
    return ws.receive_json()


# ----- transport / erreurs -------------------------------------------------


def test_healthz(client):
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_static_index_served(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "Blind Test JAB" in r.text and "logo-jab.png" in r.text
    assert "player.js" in r.text  # la racine est la page joueur


def test_static_host_page_served(client):
    r = client.get("/animateur/")
    assert r.status_code == 200
    assert "Régie animateur" in r.text and "host.js" in r.text
    assert r.headers["cache-control"] == "no-cache"  # jamais d'ancienne régie en cache
    for asset in (
        "/logo-jab.png",
        "/favicon.ico",
        "/favicon-32.png",
        "/apple-touch-icon.png",
        "/host.js",
        "/player.js",
        "/common.js",
        "/net.js",
        "/host.css",
        "/player.css",
    ):
        assert client.get(asset).status_code == 200, asset


def test_invalid_json_keeps_connection_open(client):
    ws = open_ws(client)
    ws.send_text("pas du json")
    msg = ws.receive_json()
    assert msg == {"type": "error", "code": "bad_message", "message": msg["message"]}
    ws.send_json({"role": "player"})  # sans champ type
    assert ws.receive_json()["code"] == "bad_message"
    ws.send_json({"type": "ping", "c": 42})
    pong = ws.receive_json()
    assert pong["type"] == "pong" and pong["c"] == 42 and isinstance(pong["s"], int)


def test_ping_pong(client):
    ws = open_ws(client)
    ws.send_json({"type": "ping", "c": 123456})
    msg = ws.receive_json()
    assert msg["type"] == "pong"
    assert msg["c"] == 123456
    assert msg["s"] != 123456  # horloge serveur, pas un écho


# ----- lobby / hello --------------------------------------------------------


def test_player_first_connection(client):
    ws, welcome = join_player(client, "Léa")
    assert welcome["type"] == "welcome"
    assert welcome["role"] == "player"
    assert welcome["id"] and welcome["token"]
    assert welcome["state"]["phase"] == "idle"
    lobby = ws.receive_json()  # lobby diffusé à tous
    assert lobby["type"] == "lobby"
    assert lobby["players"][0]["name"] == "Léa"
    assert lobby["players"][0]["online"] is True


def test_name_bounds_rejected(client):
    for bad in ("a", "x" * 25, "   ", None):
        ws = open_ws(client)
        msg = {"type": "hello", "role": "player"}
        if bad is not None:
            msg["name"] = bad
        ws.send_json(msg)
        err = ws.receive_json()
        assert err["type"] == "error" and err["code"] == "bad_message", bad


def test_name_taken_case_insensitive_online_and_offline(client):
    ws1, _ = join_player(client, "Léa")
    drain_until(ws1, "lobby")
    ws2 = open_ws(client)  # même nom, casse différente, joueur en ligne
    ws2.send_json({"type": "hello", "role": "player", "name": "léa"})
    assert ws2.receive_json()["code"] == "name_taken"
    ws1.close()  # Léa hors ligne : son nom reste pris
    ws3 = open_ws(client)
    ws3.send_json({"type": "hello", "role": "player", "name": "LÉA"})
    assert ws3.receive_json()["code"] == "name_taken"


def test_token_reconnect_ignores_name_and_keeps_score(client, host):
    ws1, w1 = join_player(client, "Léa")
    drain_until(ws1, "lobby")
    token = w1["token"]
    host.send_json({"type": "startRound"})
    drain_until(host, "buzzes")
    host.send_json({"type": "endRound"})
    drain_until(host, "buzzes")
    host.send_json({"type": "award", "playerId": w1["id"]})
    drain_until(host, "lobby")  # scoreboard puis lobby
    ws1.close()

    ws2 = open_ws(client)
    ws2.send_json({"type": "hello", "role": "player", "token": token, "name": "Zoé"})
    welcome = ws2.receive_json()
    assert welcome["type"] == "welcome"
    assert welcome["id"] == w1["id"]  # même id
    assert welcome["token"] == token
    lobby = drain_until(ws2, "lobby")[-1]
    me = [p for p in lobby["players"] if p["id"] == w1["id"]][0]
    assert me["name"] == "Léa"  # nom figé, « Zoé » ignoré
    assert me["score"] == 1  # score conservé
    assert me["online"] is True


def test_unknown_token_treated_as_first_connection(client):
    ws = open_ws(client)
    ws.send_json({"type": "hello", "role": "player", "token": "inconnu", "name": "Bob"})
    msg = ws.receive_json()
    assert msg["type"] == "welcome"
    assert msg["token"] != "inconnu"


def test_host_code_and_single_host(client):
    ws_bad = open_ws(client)
    assert hello_host(ws_bad, "0000")["code"] == "bad_code"
    ws_host = open_ws(client)
    msg = hello_host(ws_host)
    assert msg["type"] == "welcome" and msg["role"] == "host"
    ws2 = open_ws(client)
    assert hello_host(ws2)["code"] == "host_taken"


def test_host_role_released_on_disconnect(client):
    ws1 = open_ws(client)
    assert hello_host(ws1)["type"] == "welcome"
    ws1.close()
    ws2 = open_ws(client)
    assert hello_host(ws2)["type"] == "welcome"


def test_host_open_when_no_host_code(client, monkeypatch):
    monkeypatch.delenv("HOST_CODE", raising=False)
    ws = open_ws(client)
    msg = hello_host(ws, code="n'importe-quoi")
    assert msg["type"] == "welcome" and msg["role"] == "host"


def test_host_only_messages_forbidden_for_players(client):
    ws, _ = join_player(client, "Léa")
    drain_until(ws, "lobby")
    for m in (
        {"type": "setExpectedPlayers", "count": 4},
        {"type": "startRound"},
        {"type": "endRound"},
        {"type": "resetRound"},
        {"type": "award", "playerId": "x"},
        {"type": "resetScores"},
        {"type": "newGame"},
    ):
        ws.send_json(m)
        err = ws.receive_json()
        assert err == {"type": "error", "code": "forbidden", "message": err["message"]}, m


def test_set_expected_players(client, host):
    host.send_json({"type": "setExpectedPlayers", "count": 8})
    lobby = drain_until(host, "lobby")[-1]
    assert lobby["expected"] == 8
    for bad in (0, 65, -1, "8", 2.5, None):
        host.send_json({"type": "setExpectedPlayers", "count": bad})
        err = host.receive_json()
        assert err["code"] == "bad_message", bad


def test_lobby_full_rejects_new_players_but_not_reconnections(client, host):
    host.send_json({"type": "setExpectedPlayers", "count": 2})
    drain_until(host, "lobby")
    ws1, w1 = join_player(client, "Léa")
    _ws2, _w2 = join_player(client, "Bob")
    _ws3, err = join_player(client, "Zoé")
    assert err["type"] == "error" and err["code"] == "lobby_full"
    assert len(main.game.players) == 2
    ws1.close()  # Léa hors ligne : elle garde sa place
    drain_until(host, "lobby")
    _ws4, err = join_player(client, "Zoé")
    assert err["code"] == "lobby_full"
    _ws5, back = join_player(client, None, token=w1["token"])  # reconnexion toujours acceptée
    assert back["type"] == "welcome" and back["id"] == w1["id"]
    # L'animateur ouvre une place : Zoé peut entrer.
    host.send_json({"type": "setExpectedPlayers", "count": 3})
    drain_until(host, "lobby")
    _ws6, ok = join_player(client, "Zoé")
    assert ok["type"] == "welcome"


def test_expected_players_cannot_go_below_registered(client, host):
    join_player(client, "Léa")
    join_player(client, "Bob")
    host.send_json({"type": "setExpectedPlayers", "count": 4})
    drain_until(host, "lobby")
    host.send_json({"type": "setExpectedPlayers", "count": 1})  # sous les 2 inscrits
    err = drain_until(host, "error")[-1]
    assert err["code"] == "below_players"
    assert main.game.expected == 4
    host.send_json({"type": "setExpectedPlayers", "count": 2})  # baisse jusqu'au nombre inscrit
    assert drain_until(host, "lobby")[-1]["expected"] == 2
    host.send_json({"type": "setExpectedPlayers", "count": 1})  # partie complète : plus de baisse
    assert drain_until(host, "error")[-1]["code"] == "below_players"
    host.send_json({"type": "setExpectedPlayers", "count": 10})  # hausse toujours possible
    assert drain_until(host, "lobby")[-1]["expected"] == 10


# ----- manches / chrono -----------------------------------------------------


def test_round_cycle_and_errors(client, host):
    host.send_json({"type": "startRound", "track": {"title": "Daft Punk — One More Time"}})
    msgs = drain_until(host, "buzzes")
    rnd = [m for m in msgs if m["type"] == "round"][0]
    assert rnd["phase"] == "active" and rnd["round"] == 1
    assert isinstance(rnd["startedAt"], int)
    assert rnd["track"] == {"title": "Daft Punk — One More Time", "url": None}
    host.send_json({"type": "startRound"})  # pendant active -> round_in_progress
    assert host.receive_json()["code"] == "round_in_progress"
    host.send_json({"type": "endRound"})
    msgs = drain_until(host, "buzzes")
    rnd = [m for m in msgs if m["type"] == "round"][0]
    assert rnd["phase"] == "ended" and isinstance(rnd["endedAt"], int)
    host.send_json({"type": "endRound"})  # hors active -> not_active
    assert host.receive_json()["code"] == "not_active"
    host.send_json({"type": "startRound"})  # ended sans point ni passe -> refusé
    assert host.receive_json()["code"] == "round_not_closed"
    host.send_json({"type": "resetRound"})  # manche passée -> idle
    drain_until(host, "buzzes")
    host.send_json({"type": "startRound"})  # accepté -> manche 2
    msgs = drain_until(host, "buzzes")
    rnd = [m for m in msgs if m["type"] == "round"][0]
    assert rnd["phase"] == "active" and rnd["round"] == 2
    host.send_json({"type": "resetRound"})  # hors ended -> not_ended
    assert host.receive_json()["code"] == "not_ended"
    host.send_json({"type": "endRound"})
    drain_until(host, "buzzes")
    host.send_json({"type": "resetRound"})  # depuis ended -> idle, compteur conservé
    msgs = drain_until(host, "buzzes")
    rnd = [m for m in msgs if m["type"] == "round"][0]
    assert rnd["phase"] == "idle" and rnd["round"] == 2


# ----- buzzer ---------------------------------------------------------------


def test_buzz_order_one_per_player_and_silent_outside_active(client, host):
    ws1, w1 = join_player(client, "Léa")
    ws2, w2 = join_player(client, "Bob")
    drain_until(ws1, "lobby")
    drain_until(ws2, "lobby")
    ws1.send_json({"type": "buzz"})  # hors manche active : ignoré sans erreur
    ws1.send_json({"type": "ping", "c": 1})
    seen = drain_until(ws1, "pong")
    assert all(m["type"] != "buzz" for m in seen)

    host.send_json({"type": "startRound"})
    drain_until(host, "buzzes")
    ws1.send_json({"type": "buzz"})
    b1 = drain_until(ws1, "buzz")[-1]
    assert b1["playerId"] == w1["id"] and b1["name"] == "Léa"
    assert isinstance(b1["at"], int) and isinstance(b1["seq"], int)
    ws1.send_json({"type": "buzz"})  # double appui : ignoré silencieusement
    ws2.send_json({"type": "buzz"})
    ws2.send_json({"type": "ping", "c": 2})
    seen = drain_until(ws2, "pong")
    buzzes = [m for m in seen if m["type"] == "buzz"]
    assert len([b for b in buzzes if b["playerId"] == w1["id"]]) == 1
    assert len([b for b in buzzes if b["playerId"] == w2["id"]]) == 1

    host.send_json({"type": "endRound"})  # liste complète triée par (at, seq)
    msgs = drain_until(host, "buzzes")
    bz = [m for m in msgs if m["type"] == "buzzes"][-1]
    assert [b["playerId"] for b in bz["list"]] == [w1["id"], w2["id"]]
    assert bz["list"] == sorted(bz["list"], key=lambda b: (b["at"], b["seq"]))
    ws1.send_json({"type": "buzz"})  # en phase ended : ignoré sans erreur
    ws1.send_json({"type": "ping", "c": 3})
    seen = drain_until(ws1, "pong")
    assert all(not (m["type"] == "buzz" and m["playerId"] == w1["id"]) for m in seen)


def test_welcome_state_complete_mid_game(client, host):
    ws1, _ = join_player(client, "Léa")
    drain_until(ws1, "lobby")
    host.send_json({"type": "startRound", "track": {"title": "T"}})
    drain_until(host, "buzzes")
    ws1.send_json({"type": "buzz"})
    drain_until(ws1, "buzz")
    ws2, welcome = join_player(client, "Bob")  # rejoint en pleine manche
    st = welcome["state"]
    assert st["phase"] == "active"
    assert st["round"] == 1
    assert isinstance(st["startedAt"], int)
    assert st["endedAt"] is None
    assert st["track"] == {"title": "T", "url": None}
    assert st["awarded"] is False
    assert len(st["buzzes"]) == 1 and st["buzzes"][0]["name"] == "Léa"
    assert st["lobby"]["players"][0]["name"] == "Léa"
    assert isinstance(st["scoreboard"], list)


# ----- scores ---------------------------------------------------------------


def test_award_and_scoreboard(client, host):
    ws1, w1 = join_player(client, "Zorro")
    ws2, w2 = join_player(client, "Anna")
    drain_until(ws1, "lobby")
    host.send_json({"type": "startRound"})
    drain_until(host, "buzzes")
    host.send_json({"type": "endRound"})
    drain_until(host, "buzzes")
    host.send_json({"type": "award", "playerId": w1["id"]})
    msgs = drain_until(host, "lobby")
    sb = [m for m in msgs if m["type"] == "scoreboard"][0]
    scores = {s["playerId"]: s["score"] for s in sb["scores"]}
    assert scores[w1["id"]] == 1 and scores[w2["id"]] == 0
    assert sb["scores"][0]["playerId"] == w1["id"]  # tri score desc puis nom asc
    host.send_json({"type": "award", "playerId": w2["id"]})
    assert host.receive_json()["code"] == "already_awarded"
    host.send_json({"type": "resetRound"})
    drain_until(host, "buzzes")
    host.send_json({"type": "startRound"})
    drain_until(host, "buzzes")
    host.send_json({"type": "endRound"})
    drain_until(host, "buzzes")
    host.send_json({"type": "award", "playerId": "inconnu"})
    assert host.receive_json()["code"] == "bad_message"
    host.send_json({"type": "startRound"})  # aucun point attribué -> refusé
    assert host.receive_json()["code"] == "round_not_closed"
    host.send_json({"type": "award", "playerId": w2["id"]})
    drain_until(host, "lobby")
    host.send_json({"type": "startRound"})  # point attribué : depuis ended -> manche 3 active
    drain_until(host, "buzzes")
    host.send_json({"type": "award", "playerId": w1["id"]})
    assert host.receive_json()["code"] == "not_ended"


def test_reset_scores(client, host):
    ws1, w1 = join_player(client, "Léa")
    drain_until(ws1, "lobby")
    host.send_json({"type": "startRound"})
    drain_until(host, "buzzes")
    host.send_json({"type": "endRound"})
    drain_until(host, "buzzes")
    host.send_json({"type": "award", "playerId": w1["id"]})
    drain_until(host, "lobby")
    host.send_json({"type": "startRound"})  # manche 2 en cours au moment du reset
    drain_until(host, "buzzes")
    host.send_json({"type": "resetScores"})
    msgs = drain_until(host, "lobby")
    sb = [m for m in msgs if m["type"] == "scoreboard"][0]
    assert all(s["score"] == 0 for s in sb["scores"])
    rnd = [m for m in msgs if m["type"] == "round"][0]
    assert rnd == {"type": "round", "phase": "idle", "round": 0}  # manche en cours annulée
    seen = drain_until(ws1, "lobby", limit=40)  # le joueur reçoit aussi le retour à 0
    while not any(m == rnd for m in seen):
        seen = drain_until(ws1, "lobby", limit=40)
    assert main.game.state()["buzzes"] == [] and main.game.state()["winner"] is None
    host.send_json({"type": "startRound"})  # on repart à la manche 1
    assert [m for m in drain_until(host, "buzzes") if m["type"] == "round"][0]["round"] == 1


# ----- nouvelle partie ------------------------------------------------------


def test_new_game_resets_everything_and_disconnects_players(client, host):
    ws1, w1 = join_player(client, "Léa")
    ws2, w2 = join_player(client, "Bob")
    drain_until(ws1, "lobby")
    host.send_json({"type": "setExpectedPlayers", "count": 6})
    drain_until(host, "lobby")
    host.send_json({"type": "newGame"})
    msgs = drain_until(host, "scoreboard")
    lobby = [m for m in msgs if m["type"] == "lobby"][-1]
    assert lobby["players"] == [] and lobby["expected"] == 6  # expected conservé
    sb = [m for m in msgs if m["type"] == "scoreboard"][0]
    assert sb["scores"] == []
    rnd = [m for m in msgs if m["type"] == "round"][0]
    assert rnd["phase"] == "idle" and rnd["round"] == 0
    for ws in (ws1, ws2):  # gameReset puis déconnexion
        assert drain_until(ws, "gameReset")[-1]["type"] == "gameReset"
        with pytest.raises(WebSocketDisconnect):
            ws.receive_json()
    ws3 = open_ws(client)  # les anciens tokens ne sont plus reconnus
    ws3.send_json({"type": "hello", "role": "player", "token": w1["token"], "name": "Léa"})
    welcome = ws3.receive_json()
    assert welcome["type"] == "welcome"
    assert welcome["id"] != w1["id"] and welcome["token"] != w1["token"]


# ----- snapshot -------------------------------------------------------------


def test_snapshot_roundtrip_and_invalid(tmp_path):
    g = Game()
    p, _ = g.hello_player("Léa", None)
    g.set_expected(8)
    g.start_round({"title": "T"})
    g.buzz(p)
    g.end_round()
    g.award(p.id)

    path = tmp_path / "state.json"
    Snapshot(path).save(g)

    g2 = Game()
    Snapshot(path).load_into(g2)
    assert g2.round == 1
    assert g2.expected == 8
    assert g2.players[p.id].token == p.token
    assert g2.players[p.id].score == 1
    assert g2.players[p.id].online is False  # tous offline au redémarrage
    assert g2.phase == "idle"  # la phase repart à idle
    assert g2.buzzes == []  # les buzz ne sont pas restaurés

    bad = tmp_path / "bad.json"  # fichier invalide -> démarrage vide
    bad.write_text("{ pas du json", encoding="utf-8")
    g3 = Game()
    g3.hello_player("Bob", None)
    Snapshot(bad).load_into(g3)
    assert g3.players == {} and g3.round == 0


def test_snapshot_written_by_app_on_changes(client, host, tmp_path, monkeypatch):
    monkeypatch.setenv("SNAPSHOT_PATH", str(tmp_path / "state.json"))
    ws, w = join_player(client, "Léa")
    drain_until(ws, "lobby")
    host.send_json({"type": "startRound"})
    drain_until(host, "buzzes")
    main.app.state.snapshot.save(main.game)
    data = json.loads((tmp_path / "state.json").read_text(encoding="utf-8"))
    assert data["round"] == 1
    assert data["players"][0]["name"] == "Léa"
    assert data["players"][0]["token"] == w["token"]


# ----- reconnexion / heartbeat / horodatage ---------------------------------


def test_stale_connection_does_not_mark_reconnected_player_offline(client):
    ws1, w1 = join_player(client, "Léa")
    drain_until(ws1, "lobby")
    ws2 = open_ws(client)  # changement de réseau : nouvelle connexion avant la mort de l'ancienne
    ws2.send_json({"type": "hello", "role": "player", "token": w1["token"]})
    drain_until(ws2, "lobby")
    ws1.close()
    ws2.send_json({"type": "ping", "c": 1})
    drain_until(ws2, "pong")
    assert main.game.players[w1["id"]].online is True


def test_sweep_closes_silent_connections_after_45s(client, host):
    ws, w = join_player(client, "Léa")
    drain_until(ws, "lobby")
    drain_until(host, "lobby")
    for conn in main.manager.connections:
        if conn.role == "player":
            conn.last_seen -= main.HEARTBEAT_TIMEOUT_MS + 1
    client.portal.call(main.sweep_stale, main.now_ms())
    lobby = drain_until(host, "lobby")[-1]
    assert lobby["players"][0]["online"] is False
    with pytest.raises(WebSocketDisconnect):
        ws.receive_json()


def test_buzz_ranked_by_reception_time_not_processing_order():
    g = Game()
    late, _ = g.hello_player("Léa", None)
    early, _ = g.hello_player("Bob", None)
    g.start_round(None)
    g.buzz(late, at=1_000)  # traité en premier mais reçu après
    g.buzz(early, at=999)
    assert [b["playerId"] for b in g.buzzes] == [early.id, late.id]


# ----- pause ----------------------------------------------------------------


def round_msg(ws):
    return [m for m in drain_until(ws, "round") if m["type"] == "round"][-1]


def test_pause_freezes_round_and_resume_shifts_chrono(client, host, monkeypatch):
    clock = {"t": 1_000_000}
    monkeypatch.setattr("app.game.now_ms", lambda: clock["t"])
    ws1, w1 = join_player(client, "Léa")
    ws2, w2 = join_player(client, "Bob")
    host.send_json({"type": "startRound"})
    started = round_msg(host)["startedAt"]
    clock["t"] += 4_000  # 4 s de manche
    host.send_json({"type": "pauseRound"})
    paused = round_msg(host)
    assert paused["phase"] == "paused" and paused["pausedAt"] - paused["startedAt"] == 4_000
    assert round_msg(ws2)["phase"] == "active"
    assert round_msg(ws2)["phase"] == "paused"  # pause diffusée aux joueurs
    ws2.send_json({"type": "buzz"})  # buzz pendant la pause : ignoré
    ws2.send_json({"type": "ping", "c": 1})
    assert drain_until(ws2, "pong")[-1]["type"] == "pong"
    assert main.game.buzzes == []
    host.send_json({"type": "startRound"})  # pas de nouvelle manche pendant la pause
    assert host.receive_json()["code"] == "round_in_progress"
    clock["t"] += 30_000  # 30 s de pause
    host.send_json({"type": "resumeRound"})
    resumed = round_msg(host)
    assert resumed["phase"] == "active" and resumed["resumed"] is True
    assert resumed["startedAt"] == started + 30_000  # la pause ne compte pas dans le chrono
    assert clock["t"] - resumed["startedAt"] == 4_000
    host.send_json({"type": "resumeRound"})  # plus en pause
    assert host.receive_json()["code"] == "not_paused"


def test_award_during_pause_ends_round(client, host):
    ws1, w1 = join_player(client, "Léa")
    drain_until(ws1, "lobby")
    host.send_json({"type": "startRound"})
    drain_until(host, "buzzes")
    ws1.send_json({"type": "buzz"})
    drain_until(host, "buzz")
    host.send_json({"type": "pauseRound"})
    paused = round_msg(host)
    host.send_json({"type": "award", "playerId": w1["id"]})
    msgs = drain_until(host, "lobby")
    ended = [m for m in msgs if m["type"] == "round"][0]
    assert ended["phase"] == "ended" and ended["endedAt"] == paused["pausedAt"]
    sb = [m for m in msgs if m["type"] == "scoreboard"][0]
    assert sb["scores"][0]["score"] == 1
    host.send_json({"type": "startRound"})  # point attribué -> manche suivante possible
    assert round_msg(host)["phase"] == "active"


def test_skip_during_pause_returns_to_idle(client, host):
    host.send_json({"type": "startRound"})
    drain_until(host, "buzzes")
    host.send_json({"type": "pauseRound"})
    round_msg(host)
    host.send_json({"type": "resetRound"})
    assert round_msg(host)["phase"] == "idle"
    drain_until(host, "buzzes")
    host.send_json({"type": "pauseRound"})  # hors manche active
    assert host.receive_json()["code"] == "not_active"


def test_point_awarded_announced_to_all_players(client, host):
    ws1, w1 = join_player(client, "Léa")
    ws2, w2 = join_player(client, "Bob")
    host.send_json({"type": "startRound"})
    drain_until(host, "buzzes")
    host.send_json({"type": "endRound"})
    drain_until(host, "buzzes")
    host.send_json({"type": "award", "playerId": w1["id"]})
    expected = {"type": "pointAwarded", "round": 1, "playerId": w1["id"], "name": "Léa"}
    for ws in (host, ws1, ws2):  # le gagnant, le perdant et la régie
        assert drain_until(ws, "pointAwarded")[-1] == expected
    # Un joueur qui (re)arrive retrouve le gagnant dans l'état de la manche.
    _ws3, w3 = join_player(client, "Zoé")
    assert w3["state"]["winner"] == {"playerId": w1["id"], "name": "Léa"}
    host.send_json({"type": "resetRound"})
    drain_until(host, "buzzes")
    assert main.game.state()["winner"] is None  # effacé à la manche suivante


# ----- KO (mauvaise réponse) ------------------------------------------------


def test_ko_blocks_player_until_end_of_round_and_others_can_rebuzz(client, host):
    ws1, w1 = join_player(client, "Léa")
    ws2, w2 = join_player(client, "Bob")
    ws3, w3 = join_player(client, "Zoé")
    host.send_json({"type": "startRound"})
    drain_until(host, "buzzes")
    ws1.send_json({"type": "buzz"})
    drain_until(host, "buzz")
    host.send_json({"type": "markKo", "playerId": w1["id"]})  # hors pause -> refusé
    assert host.receive_json()["code"] == "not_paused"
    ws2.send_json({"type": "buzz"})
    drain_until(host, "buzz")
    host.send_json({"type": "pauseRound"})
    round_msg(host)
    host.send_json({"type": "markKo", "playerId": w3["id"]})  # Zoé n'a pas buzzé
    assert host.receive_json()["code"] == "bad_message"
    host.send_json({"type": "markKo", "playerId": w1["id"]})
    expected = {"type": "ko", "round": 1, "playerId": w1["id"], "name": "Léa"}
    for ws in (host, ws1, ws2):
        assert drain_until(ws, "ko")[-1] == expected
    host.send_json({"type": "markKo", "playerId": w1["id"]})
    assert host.receive_json()["code"] == "already_ko"
    host.send_json({"type": "award", "playerId": w1["id"]})  # un KO ne peut pas gagner
    assert host.receive_json()["code"] == "player_ko"
    host.send_json({"type": "resumeRound"})
    resumed = round_msg(host)
    assert resumed["buzzes"] == [] and resumed["ko"] == [{"playerId": w1["id"], "name": "Léa"}]
    ws1.send_json({"type": "buzz"})  # Léa KO : ignorée
    ws2.send_json({"type": "buzz"})  # Bob non KO : peut rebuzzer
    buzz = drain_until(host, "buzz")[-1]
    assert buzz["playerId"] == w2["id"]
    assert [b["playerId"] for b in main.game.buzzes] == [w2["id"]]
    assert main.game.state()["ko"] == [{"playerId": w1["id"], "name": "Léa"}]
    # Manche suivante : plus personne n'est KO.
    host.send_json({"type": "endRound"})
    drain_until(host, "buzzes")
    host.send_json({"type": "resetRound"})
    drain_until(host, "buzzes")
    host.send_json({"type": "startRound"})
    drain_until(host, "buzzes")
    assert main.game.ko == []
    ws1.send_json({"type": "buzz"})
    assert drain_until(host, "buzz")[-1]["playerId"] == w1["id"]


def test_adjust_score_plus_minus_one_at_any_time(client, host):
    ws1, w1 = join_player(client, "Léa")
    host.send_json({"type": "adjustScore", "playerId": w1["id"], "delta": -1})  # déjà à 0
    assert drain_until(host, "error")[-1]["code"] == "score_min"
    host.send_json({"type": "startRound"})  # en pleine manche : autorisé
    drain_until(host, "buzzes")
    for _ in range(2):
        host.send_json({"type": "adjustScore", "playerId": w1["id"], "delta": 1})
        drain_until(host, "lobby")
    host.send_json({"type": "adjustScore", "playerId": w1["id"], "delta": -1})
    msgs = drain_until(host, "lobby")
    sb = [m for m in msgs if m["type"] == "scoreboard"][0]
    assert sb["scores"][0]["score"] == 1
    sb_player = drain_until(ws1, "scoreboard", limit=40)[-1]  # les joueurs sont prévenus
    assert sb_player["scores"][0]["score"] == 1
    assert main.game.phase == "active" and main.game.awarded is False  # manche intacte
    for bad in (2, 0, "1", None):
        host.send_json({"type": "adjustScore", "playerId": w1["id"], "delta": bad})
        assert host.receive_json()["code"] == "bad_message", bad
    host.send_json({"type": "adjustScore", "playerId": "inconnu", "delta": 1})
    assert host.receive_json()["code"] == "bad_message"
    ws1.send_json({"type": "adjustScore", "playerId": w1["id"], "delta": 1})  # joueur
    assert drain_until(ws1, "error")[-1]["code"] == "forbidden"


def test_host_logout_releases_role(client):
    ws1 = open_ws(client)
    assert hello_host(ws1)["type"] == "welcome"
    ws1.send_json({"type": "logout"})
    assert ws1.receive_json() == {"type": "loggedOut"}
    # La connexion reste ouverte mais n'a plus les droits de la régie.
    ws1.send_json({"type": "startRound"})
    assert ws1.receive_json()["code"] == "forbidden"
    # Un autre animateur peut ouvrir la régie, la partie est conservée.
    ws2 = open_ws(client)
    assert hello_host(ws2)["type"] == "welcome"
    ws2.close()
    # Le même WebSocket peut se reconnecter comme animateur.
    assert hello_host(ws1)["type"] == "welcome"


def test_logout_forbidden_for_player(client):
    ws, _ = join_player(client, "Alice")
    ws.send_json({"type": "logout"})
    assert drain_until(ws, "error")[-1]["code"] == "forbidden"


def test_remove_player_frees_a_place(client, host):
    host.send_json({"type": "setExpectedPlayers", "count": 2})
    drain_until(host, "lobby")
    ws_lea, w_lea = join_player(client, "Léa")
    ws_bob, w_bob = join_player(client, "Bob")
    assert join_player(client, "Zoé")[1]["code"] == "lobby_full"
    # Léa a buzzé dans la manche en cours.
    host.send_json({"type": "startRound"})
    drain_until(host, "buzzes")
    ws_lea.send_json({"type": "buzz"})
    drain_until(host, "buzz")

    host.send_json({"type": "removePlayer", "playerId": w_lea["id"]})
    seen = drain_until(host, "scoreboard")
    removed = next(m for m in seen if m["type"] == "playerRemoved")
    assert removed == {"type": "playerRemoved", "playerId": w_lea["id"], "name": "Léa"}
    assert next(m for m in seen if m["type"] == "buzzes")["list"] == []
    lobby = next(m for m in seen if m["type"] == "lobby")
    assert [p["name"] for p in lobby["players"]] == ["Bob"]
    # Léa est prévenue puis déconnectée ; Bob est prévenu.
    assert drain_until(ws_lea, "playerRemoved")[-1]["playerId"] == w_lea["id"]
    with pytest.raises(WebSocketDisconnect):
        ws_lea.receive_json()
    assert drain_until(ws_bob, "playerRemoved")[-1]["name"] == "Léa"
    # La place libérée permet à Zoé d'entrer.
    assert join_player(client, "Zoé")[1]["type"] == "welcome"


def test_removed_player_token_is_refused_once(client, host):
    ws, w = join_player(client, "Léa")
    host.send_json({"type": "removePlayer", "playerId": w["id"]})
    drain_until(host, "scoreboard")
    # Reconnexion auto avec l'ancien token (+ nom) : refusée, pas de réinscription silencieuse.
    _ws2, err = join_player(client, "Léa", token=w["token"])
    assert err["code"] == "removed"
    assert main.game.players == {}
    # Elle peut ensuite rejoindre volontairement s'il reste une place.
    assert join_player(client, "Léa")[1]["type"] == "welcome"


def test_remove_unknown_player_and_forbidden_for_players(client, host):
    host.send_json({"type": "removePlayer", "playerId": "inconnu"})
    assert drain_until(host, "error")[-1]["code"] == "bad_message"
    ws, w = join_player(client, "Léa")
    ws.send_json({"type": "removePlayer", "playerId": w["id"]})
    assert drain_until(ws, "error")[-1]["code"] == "forbidden"


def test_qr_code_of_game_url(client):
    r = client.get("/qr.svg", params={"url": "https://blindtest.example.fr/"})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("image/svg+xml")
    assert r.text.startswith("<svg") and "viewBox" in r.text
    assert client.get("/qr.svg", params={"url": "javascript:alert(1)"}).status_code == 400
    assert client.get("/qr.svg", params={"url": "https://x.fr/" + "a" * 400}).status_code == 422
    assert client.get("/qr.svg").status_code == 422


def test_host_takeover_with_force(client):
    ws1 = open_ws(client)
    w1 = hello_host(ws1)
    assert w1["type"] == "welcome" and w1["session"]
    ws2 = open_ws(client)
    assert hello_host(ws2)["code"] == "host_taken"
    # Mauvais code : pas de prise de main possible.
    ws2.send_json({"type": "hello", "role": "host", "code": "faux", "force": True})
    assert ws2.receive_json()["code"] == "bad_code"
    # « Prendre la main » avec le bon code.
    ws2.send_json({"type": "hello", "role": "host", "code": "1234", "force": True})
    w2 = ws2.receive_json()
    assert w2["type"] == "welcome" and w2["session"] != w1["session"]
    assert ws1.receive_json() == {"type": "hostReplaced"}
    ws1.send_json({"type": "startRound"})
    assert ws1.receive_json()["code"] == "forbidden"
    ws2.send_json({"type": "startRound"})
    assert drain_until(ws2, "round")[-1]["phase"] == "active"
    # L'ancienne régie qui se reconnecte avec sa session est renvoyée, sans reprendre la main.
    ws3 = open_ws(client)
    ws3.send_json({"type": "hello", "role": "host", "code": "1234", "session": w1["session"]})
    assert ws3.receive_json()["code"] == "host_replaced"
    assert main.manager.host is not None and main.manager.host.role == "host"
    # La fermeture de l'ancienne connexion ne libère pas la régie reprise.
    ws1.close()
    ws4 = open_ws(client)
    assert hello_host(ws4)["code"] == "host_taken"


def test_host_reconnects_at_once_with_its_session(client):
    ws1 = open_ws(client)
    w1 = hello_host(ws1)
    # Coupure réseau : l'ancienne connexion n'est pas encore détectée morte.
    ws2 = open_ws(client)
    ws2.send_json({"type": "hello", "role": "host", "code": "1234", "session": w1["session"]})
    w2 = ws2.receive_json()
    assert w2["type"] == "welcome" and w2["session"] == w1["session"]
    assert ws1.receive_json() == {"type": "hostReplaced"}


def test_player_leaves_and_name_is_taken_over_with_score(client, host):
    host.send_json({"type": "setExpectedPlayers", "count": 2})
    drain_until(host, "lobby")
    ws_lea, w_lea = join_player(client, "Léa")
    join_player(client, "Bob")
    host.send_json({"type": "adjustScore", "playerId": w_lea["id"], "delta": 1})
    host.send_json({"type": "adjustScore", "playerId": w_lea["id"], "delta": 1})
    drain_until(host, "scoreboard")
    drain_until(host, "scoreboard")

    ws_lea.send_json({"type": "leave"})
    assert drain_until(ws_lea, "leftGame")[-1] == {"type": "leftGame"}
    seen = drain_until(host, "scoreboard")  # lobby puis scoreboard diffusés après le départ
    lobby = [m for m in seen if m["type"] == "lobby"][-1]
    lea = next(p for p in lobby["players"] if p["id"] == w_lea["id"])
    assert lea["left"] is True and lea["online"] is False and lea["score"] == 2
    # La connexion n'est plus joueur : un buzz est ignoré, leave refusé.
    ws_lea.send_json({"type": "leave"})
    assert drain_until(ws_lea, "error")[-1]["code"] == "forbidden"
    # Partie complète (2/2) : un nouveau nom est refusé...
    assert join_player(client, "Zoé")[1]["code"] == "lobby_full"
    # ... mais le nom libéré peut être repris (casse indifférente) avec le score de Léa.
    _ws, back = join_player(client, "léa")
    assert back["type"] == "welcome" and back["id"] == w_lea["id"]
    assert back["token"] != w_lea["token"]
    me = next(p for p in back["state"]["lobby"]["players"] if p["id"] == w_lea["id"])
    assert me["score"] == 2 and me["online"] is True and me["left"] is False
    # L'ancien token ne sert plus à rien.
    assert w_lea["token"] not in main.game.by_token


def test_offline_player_name_stays_taken(client):
    ws, _ = join_player(client, "Léa")
    ws.close()
    assert join_player(client, "Léa")[1]["code"] == "name_taken"


def test_leave_forbidden_for_host(client, host):
    host.send_json({"type": "leave"})
    assert drain_until(host, "error")[-1]["code"] == "forbidden"
