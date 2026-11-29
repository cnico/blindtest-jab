"""Machine à états de la partie : phases idle -> active -> ended -> (idle | active).

Toute l'horodatation est générée côté serveur (int(time.time() * 1000)) à la réception
des messages ; aucune horloge client n'est utilisée pour le classement.
"""

import secrets
import time


def now_ms() -> int:
    """Horloge serveur en millisecondes — seule source de vérité."""
    return int(time.time() * 1000)


class GameError(Exception):
    """Erreur fonctionnelle -> {type:"error", code, message} sans fermer la connexion."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


class Player:
    def __init__(self, name: str, token: str):
        self.id = "p" + secrets.token_hex(8)
        self.name = name
        self.token = token
        self.online = True
        self.score = 0

    def to_lobby(self) -> dict:
        return {"id": self.id, "name": self.name, "online": self.online, "score": self.score}

    def to_snapshot(self) -> dict:
        return {"id": self.id, "name": self.name, "token": self.token, "score": self.score}


class Game:
    """État complet d'une session de jeu (une seule partie à la fois, en mémoire)."""

    def __init__(self) -> None:
        self.expected = 0
        self.reset_all()

    def reset(self) -> None:
        """Reset complet (démarrage serveur sans snapshot valide)."""
        self.expected = 0
        self.reset_all()

    def reset_all(self) -> None:
        """Nouvelle partie : tout est effacé sauf le nombre de joueurs attendus."""
        expected = self.expected
        self.phase = "idle"  # idle | active | ended
        self.round = 0
        self.started_at: int | None = None
        self.ended_at: int | None = None
        self.track: dict | None = None
        self.awarded = False
        self.buzzes: list[dict] = []  # [{playerId, name, at, seq}] triés par (at, seq)
        self.seq = 0  # compteur monotonique serveur de départage
        self.players: dict[str, Player] = {}
        self.by_token: dict[str, str] = {}
        self.expected = expected
        self.award_history: list[dict] = []  # [{round, playerId}]

    # ----- lobby / joueurs -------------------------------------------------

    def hello_player(self, name: str | None, token: str | None) -> tuple[Player, bool]:
        """Reconnexion par token (name ignoré) ou première connexion avec name.

        Retourne (player, reconnected). Lève GameError(bad_message|name_taken).
        """
        if token and token in self.by_token:
            player = self.players[self.by_token[token]]
            player.online = True
            return player, True
        # Le token est inconnu (ex. redémarrage sans snapshot) : première connexion.
        if name is None:
            raise GameError("bad_message", "Le champ name est requis.")
        clean = name.strip()
        if not 2 <= len(clean) <= 24:
            raise GameError("bad_message", "Le nom doit faire entre 2 et 24 caractères.")
        key = clean.casefold()
        for p in self.players.values():
            if p.name.casefold() == key:
                raise GameError("name_taken", f"Le nom « {p.name} » est déjà pris.")
        player = Player(clean, secrets.token_urlsafe(24))
        self.players[player.id] = player
        self.by_token[player.token] = player.id
        return player, False

    def set_expected(self, count: object) -> None:
        if not isinstance(count, int) or isinstance(count, bool) or not 1 <= count <= 64:
            raise GameError("bad_message", "Le nombre de joueurs attendus doit être entre 1 et 64.")
        self.expected = count

    def remove_player_connections(self) -> None:
        """newGame : tous les joueurs (et leurs tokens) sont supprimés."""
        self.players.clear()
        self.by_token.clear()

    def new_game(self) -> None:
        self.reset_all()

    # ----- manches ---------------------------------------------------------

    def start_round(self, track: dict | None) -> dict:
        if self.phase == "active":
            raise GameError("round_in_progress", "Une manche est déjà en cours.")
        self.round += 1
        self.started_at = now_ms()
        self.ended_at = None
        self.track = track or None
        self.awarded = False
        self.buzzes = []
        self.phase = "active"
        return {
            "type": "round",
            "phase": "active",
            "round": self.round,
            "startedAt": self.started_at,
            "track": self.track,
        }

    def end_round(self) -> dict:
        if self.phase != "active":
            raise GameError("not_active", "Aucune manche en cours à terminer.")
        self.ended_at = now_ms()
        self.phase = "ended"
        return {
            "type": "round",
            "phase": "ended",
            "round": self.round,
            "startedAt": self.started_at,
            "endedAt": self.ended_at,
        }

    def reset_round(self) -> dict:
        if self.phase != "ended":
            raise GameError("not_ended", "La manche n'est pas terminée.")
        self.phase = "idle"
        self.buzzes = []
        self.ended_at = None
        return {"type": "round", "phase": "idle", "round": self.round}

    # ----- buzzer ----------------------------------------------------------

    def buzz(self, player: Player) -> dict | None:
        """Enregistre le premier buzz du joueur pour la manche active, sinon ignore.

        Retourne le message {type:"buzz", ...} ou None si ignoré (jamais d'erreur).
        """
        if self.phase != "active":
            return None
        if any(b["playerId"] == player.id for b in self.buzzes):
            return None  # idempotent : un seul buzz par joueur et par manche
        self.seq += 1
        entry = {"playerId": player.id, "name": player.name, "at": now_ms(), "seq": self.seq}
        self.buzzes.append(entry)
        self.buzzes.sort(key=lambda b: (b["at"], b["seq"]))
        return {"type": "buzz", **entry}

    def buzzes_sorted(self) -> list[dict]:
        return sorted(self.buzzes, key=lambda b: (b["at"], b["seq"]))

    # ----- scores ----------------------------------------------------------

    def award(self, player_id: object) -> None:
        if self.phase != "ended":
            raise GameError("not_ended", "Le point ne peut être attribué qu'une manche terminée.")
        if self.awarded:
            raise GameError("already_awarded", "Un point a déjà été attribué pour cette manche.")
        if not isinstance(player_id, str) or player_id not in self.players:
            raise GameError("bad_message", "playerId inconnu.")
        player = self.players[player_id]
        player.score += 1
        self.awarded = True
        self.award_history.append({"round": self.round, "playerId": player_id})

    def reset_scores(self) -> None:
        for p in self.players.values():
            p.score = 0
        self.award_history = []

    # ----- vues ------------------------------------------------------------

    def lobby(self) -> dict:
        return {
            "type": "lobby",
            "expected": self.expected,
            "players": [p.to_lobby() for p in self.players.values()],
        }

    def scoreboard(self) -> dict:
        scores = [
            {"playerId": p.id, "name": p.name, "score": p.score, "online": p.online}
            for p in self.players.values()
        ]
        scores.sort(key=lambda s: (-s["score"], s["name"].casefold()))
        return {"type": "scoreboard", "scores": scores}

    def state(self) -> dict:
        """Snapshot complet de l'état, inclus dans welcome.state à la (re)connexion."""
        return {
            "phase": self.phase,
            "round": self.round,
            "startedAt": self.started_at,
            "endedAt": self.ended_at,
            "track": self.track,
            "awarded": self.awarded,
            "buzzes": self.buzzes_sorted(),
            "scoreboard": self.scoreboard()["scores"],
            "lobby": {k: v for k, v in self.lobby().items() if k != "type"},
        }

    # ----- snapshot --------------------------------------------------------

    def to_snapshot(self) -> dict:
        return {
            "round": self.round,
            "expected": self.expected,
            "players": [p.to_snapshot() for p in self.players.values()],
        }

    def load_snapshot(self, data: dict) -> None:
        """Restore joueurs (tokens, tous offline), scores et numéro de manche.

        Les buzz lists ne sont pas restaurées et la phase repart à idle.
        """
        players = data.get("players")
        if not isinstance(players, list):
            raise ValueError("snapshot invalide")
        self.reset_all()
        self.round = data.get("round", 0) if isinstance(data.get("round"), int) else 0
        self.expected = data.get("expected", 0) if isinstance(data.get("expected"), int) else 0
        for raw in players:
            p = Player(raw["name"], raw["token"])
            p.id = raw["id"]
            p.score = raw.get("score", 0)
            p.online = False
            self.players[p.id] = p
            self.by_token[p.token] = p.id
