"""Machine à états de la partie : idle -> active <-> paused -> ended -> (idle | active).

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
        # A quitté la partie volontairement : sa place et son score sont gardés, et son nom
        # peut être repris par quelqu'un qui rejoint avec ce nom (il retrouve alors le score).
        self.left = False

    def to_lobby(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "online": self.online,
            "left": self.left,
            "score": self.score,
        }

    def to_snapshot(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "token": self.token,
            "score": self.score,
            "left": self.left,
        }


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
        self.phase = "idle"  # idle | active | paused | ended
        self.paused_at: int | None = None  # instant de mise en pause (chrono figé)
        self.round = 0
        self.started_at: int | None = None
        self.ended_at: int | None = None
        self.track: dict | None = None
        self.awarded = False
        self.winner: dict | None = None  # {playerId, name} du point de la manche courante
        # Joueurs mis KO (mauvaise réponse) pendant une pause : bloqués jusqu'à la fin de la
        # manche. [{playerId, name}] dans l'ordre des KO.
        self.ko: list[dict] = []
        self.buzzes: list[dict] = []  # [{playerId, name, at, seq}] triés par (at, seq)
        self.seq = 0  # compteur monotonique serveur de départage
        self.players: dict[str, Player] = {}
        self.by_token: dict[str, str] = {}
        self.expected = expected
        self.award_history: list[dict] = []  # [{round, playerId}]
        # Tokens des joueurs retirés par l'animateur : leur reconnexion automatique est refusée
        # (`removed`) au lieu de les réinscrire en silence ; ils peuvent rejoindre à nouveau.
        self.removed_tokens: set[str] = set()

    # ----- lobby / joueurs -------------------------------------------------

    def hello_player(self, name: str | None, token: str | None) -> tuple[Player, bool]:
        """Reconnexion par token (name ignoré) ou première connexion avec name.

        Retourne (player, reconnected). Lève GameError(bad_message|name_taken).
        """
        if token and token in self.by_token:
            player = self.players[self.by_token[token]]
            player.online = True
            return player, True
        if token and token in self.removed_tokens:
            self.removed_tokens.discard(token)  # signalé une fois, puis inscription normale
            raise GameError("removed", "L'animateur t'a retiré de la partie.")
        # Le token est inconnu (ex. redémarrage sans snapshot) : première connexion.
        if name is None:
            raise GameError("bad_message", "Le champ name est requis.")
        clean = name.strip()
        if not 2 <= len(clean) <= 24:
            raise GameError("bad_message", "Le nom doit faire entre 2 et 24 caractères.")
        key = clean.casefold()
        for p in self.players.values():
            if p.name.casefold() == key:
                if p.left:
                    # Nom libéré par un joueur parti : on reprend sa place et son score (même
                    # si la partie est complète, puisque la place est déjà la sienne).
                    p.left = False
                    p.online = True
                    p.token = secrets.token_urlsafe(24)
                    self.by_token[p.token] = p.id
                    return p, True
                raise GameError("name_taken", f"Le nom « {p.name} » est déjà pris.")
        # Places limitées au nombre attendu (0 = non défini, pas de limite). Les joueurs
        # hors ligne gardent leur place ; la reconnexion par token n'est jamais bloquée.
        if self.expected > 0 and len(self.players) >= self.expected:
            raise GameError(
                "lobby_full", f"La partie est complète ({self.expected} joueurs maximum)."
            )
        player = Player(clean, secrets.token_urlsafe(24))
        self.players[player.id] = player
        self.by_token[player.token] = player.id
        return player, False

    def leave_player(self, player_id: str) -> Player:
        """Le joueur quitte la partie : hors ligne, nom libéré, score et place conservés.

        Son token est invalidé : seule une nouvelle inscription avec ce nom le fait revenir.
        """
        player = self.players[player_id]
        self.by_token.pop(player.token, None)
        player.token = secrets.token_urlsafe(24)  # jeton inconnu de tous
        player.left = True
        player.online = False
        return player

    def remove_player(self, player_id: object) -> Player:
        """Retire un joueur de la partie (à tout moment) : sa place se libère.

        Son score, son buzz et son éventuel KO de la manche en cours disparaissent. Le point
        déjà attribué dans la manche (winner) reste affiché tel quel.
        """
        if not isinstance(player_id, str) or player_id not in self.players:
            raise GameError("bad_message", "playerId inconnu.")
        player = self.players.pop(player_id)
        self.by_token.pop(player.token, None)
        self.removed_tokens.add(player.token)
        self.buzzes = [b for b in self.buzzes if b["playerId"] != player_id]
        self.ko = [k for k in self.ko if k["playerId"] != player_id]
        self.award_history = [a for a in self.award_history if a["playerId"] != player_id]
        return player

    def set_expected(self, count: object) -> None:
        if not isinstance(count, int) or isinstance(count, bool) or not 1 <= count <= 64:
            raise GameError("bad_message", "Le nombre de joueurs attendus doit être entre 1 et 64.")
        # On peut toujours augmenter ; on ne peut pas descendre sous le nombre de joueurs
        # inscrits (en ligne ou non) : partie complète = plus de baisse possible.
        if count < len(self.players):
            raise GameError(
                "below_players",
                f"Impossible de descendre sous {len(self.players)} : "
                f"{len(self.players)} joueurs sont déjà inscrits.",
            )
        self.expected = count

    def new_game(self) -> None:
        self.reset_all()

    # ----- manches ---------------------------------------------------------

    def start_round(self, track: dict | None) -> dict:
        if self.phase in ("active", "paused"):
            raise GameError("round_in_progress", "Une manche est déjà en cours.")
        if self.phase == "ended" and not self.awarded:
            # La manche terminée doit être soldée : point attribué ou manche passée.
            raise GameError(
                "round_not_closed",
                "Attribue le point ou passe la manche avant d'en lancer une nouvelle.",
            )
        self.round += 1
        self.started_at = now_ms()
        self.ended_at = None
        self.paused_at = None
        self.track = track or None
        self.awarded = False
        self.winner = None
        self.ko = []
        self.buzzes = []
        self.phase = "active"
        return {
            "type": "round",
            "phase": "active",
            "round": self.round,
            "startedAt": self.started_at,
            "track": self.track,
        }

    def pause_round(self) -> dict:
        if self.phase != "active":
            raise GameError("not_active", "Aucune manche en cours à mettre en pause.")
        self.paused_at = now_ms()
        self.phase = "paused"
        return {
            "type": "round",
            "phase": "paused",
            "round": self.round,
            "startedAt": self.started_at,
            "pausedAt": self.paused_at,
        }

    def resume_round(self) -> dict:
        """Annule la pause : le chrono reprend là où il s'était arrêté.

        startedAt est décalé de la durée de la pause, donc `now - startedAt` exclut la pause.
        """
        if self.phase != "paused" or self.paused_at is None or self.started_at is None:
            raise GameError("not_paused", "La manche n'est pas en pause.")
        self.started_at += now_ms() - self.paused_at
        self.paused_at = None
        self.phase = "active"
        # Les buzz sont effacés : les joueurs non KO peuvent rebuzzer, les KO restent bloqués.
        self.buzzes = []
        return {
            "type": "round",
            "phase": "active",
            "round": self.round,
            "startedAt": self.started_at,
            "track": self.track,
            "resumed": True,
            "buzzes": [],
            "ko": list(self.ko),
        }

    def mark_ko(self, player_id: object) -> dict:
        """Mauvaise réponse : le joueur (qui a buzzé) est bloqué jusqu'à la fin de la manche."""
        if self.phase != "paused":
            raise GameError("not_paused", "Un joueur ne peut être mis KO que pendant la pause.")
        buzz = next((b for b in self.buzzes if b["playerId"] == player_id), None)
        if buzz is None:
            raise GameError("bad_message", "Ce joueur n'a pas buzzé pendant cette manche.")
        if self.is_ko(buzz["playerId"]):
            raise GameError("already_ko", f"{buzz['name']} est déjà KO.")
        entry = {"playerId": buzz["playerId"], "name": buzz["name"]}
        self.ko.append(entry)
        return {"type": "ko", "round": self.round, **entry}

    def is_ko(self, player_id: str) -> bool:
        return any(k["playerId"] == player_id for k in self.ko)

    def end_round(self) -> dict:
        if self.phase not in ("active", "paused"):
            raise GameError("not_active", "Aucune manche en cours à terminer.")
        # Depuis la pause, la manche se termine à l'instant de la pause (chrono figé).
        self.ended_at = self.paused_at if self.phase == "paused" else now_ms()
        self.paused_at = None
        self.phase = "ended"
        return {
            "type": "round",
            "phase": "ended",
            "round": self.round,
            "startedAt": self.started_at,
            "endedAt": self.ended_at,
        }

    def reset_round(self) -> dict:
        if self.phase not in ("ended", "paused"):
            raise GameError("not_ended", "La manche n'est pas terminée.")
        self.phase = "idle"
        self.buzzes = []
        self.ended_at = None
        self.paused_at = None
        self.winner = None
        self.ko = []
        return {"type": "round", "phase": "idle", "round": self.round}

    # ----- buzzer ----------------------------------------------------------

    def buzz(self, player: Player, at: int | None = None) -> dict | None:
        """Enregistre le premier buzz du joueur pour la manche active, sinon ignore.

        `at` = horloge serveur relevée à la réception de la trame (avant toute attente).
        Retourne le message {type:"buzz", ...} ou None si ignoré (jamais d'erreur).
        """
        if self.phase != "active":
            return None
        if self.is_ko(player.id):
            return None  # mauvaise réponse : bloqué jusqu'à la fin de la manche
        if any(b["playerId"] == player.id for b in self.buzzes):
            return None  # idempotent : un seul buzz par joueur (jusqu'à une reprise de pause)
        self.seq += 1
        entry = {
            "playerId": player.id,
            "name": player.name,
            "at": now_ms() if at is None else at,
            "seq": self.seq,
        }
        self.buzzes.append(entry)
        self.buzzes.sort(key=lambda b: (b["at"], b["seq"]))  # liste toujours triée
        return {"type": "buzz", **entry}

    # ----- scores ----------------------------------------------------------

    def award(self, player_id: object) -> dict | None:
        """Attribue le point. Depuis la pause, termine d'abord la manche.

        Retourne le message `round` (phase ended) à diffuser si la manche a été terminée ici.
        """
        if self.phase not in ("ended", "paused"):
            raise GameError("not_ended", "Le point ne peut être attribué qu'une manche terminée.")
        if self.awarded:
            raise GameError("already_awarded", "Un point a déjà été attribué pour cette manche.")
        if not isinstance(player_id, str) or player_id not in self.players:
            raise GameError("bad_message", "playerId inconnu.")
        if self.is_ko(player_id):
            raise GameError("player_ko", "Ce joueur a donné une mauvaise réponse (KO).")
        round_msg = self.end_round() if self.phase == "paused" else None
        player = self.players[player_id]
        player.score += 1
        self.awarded = True
        self.winner = {"playerId": player.id, "name": player.name}
        self.award_history.append({"round": self.round, "playerId": player_id})
        return round_msg

    def adjust_score(self, player_id: object, delta: int) -> None:
        """Correction manuelle (+1 / -1) par l'animateur, à tout moment de la partie.

        Indépendante de la manche : ni gagnant, ni historique d'attribution. Score jamais < 0.
        """
        if not isinstance(player_id, str) or player_id not in self.players:
            raise GameError("bad_message", "playerId inconnu.")
        player = self.players[player_id]
        if player.score + delta < 0:
            raise GameError("score_min", f"Le score de {player.name} est déjà à 0.")
        player.score += delta

    def reset_scores(self) -> dict:
        """Scores à 0 et retour à la manche 1 : la manche en cours éventuelle est annulée.

        Les joueurs restent inscrits. Retourne le message `round` (idle, round 0) à diffuser.
        """
        for p in self.players.values():
            p.score = 0
        self.award_history = []
        self.round = 0
        self.phase = "idle"
        self.started_at = None
        self.ended_at = None
        self.paused_at = None
        self.track = None
        self.awarded = False
        self.winner = None
        self.ko = []
        self.buzzes = []
        return {"type": "round", "phase": "idle", "round": 0}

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
            "pausedAt": self.paused_at,
            "track": self.track,
            "awarded": self.awarded,
            "winner": self.winner,
            "ko": list(self.ko),
            "buzzes": list(self.buzzes),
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
            p.left = bool(raw.get("left", False))
            p.online = False
            self.players[p.id] = p
            self.by_token[p.token] = p.id
