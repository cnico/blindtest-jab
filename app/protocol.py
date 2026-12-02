"""Protocole temps réel : messages JSON texte sur WebSocket /ws, champ `type` obligatoire.

Entrants : modèles pydantic (union discriminée sur `type`). Sortants : dicts construits
ici, envoyés tels quels par le serveur.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, RootModel

# ----- messages entrants (client -> serveur) -------------------------------


class Track(BaseModel):
    """Métadonnées du morceau (affichage uniquement, jamais de synchro audio)."""

    title: str | None = None
    url: str | None = None


class HelloMessage(BaseModel):
    type: Literal["hello"]
    role: Literal["host", "player"]
    code: str | None = None  # host uniquement (HOST_CODE)
    session: str | None = None  # host uniquement : session de régie reçue dans welcome
    force: bool = False  # host uniquement : « Prendre la main » sur la régie déjà ouverte
    name: str | None = None  # player uniquement (ignoré si token reconnu)
    token: str | None = None  # player uniquement (reconnexion)


class PingMessage(BaseModel):
    type: Literal["ping"]
    c: int  # horloge client (ms) au moment de l'envoi


class BuzzMessage(BaseModel):
    type: Literal["buzz"]


class LeaveMessage(BaseModel):
    """Le joueur quitte la partie (bouton « Quitter la partie »)."""

    type: Literal["leave"]


class SetExpectedPlayersMessage(BaseModel):
    type: Literal["setExpectedPlayers"]
    count: int = Field(strict=True)  # "8" ou 2.5 -> bad_message, pas de coercion


class StartRoundMessage(BaseModel):
    type: Literal["startRound"]
    track: Track | None = None


class EndRoundMessage(BaseModel):
    type: Literal["endRound"]


class PauseRoundMessage(BaseModel):
    type: Literal["pauseRound"]


class ResumeRoundMessage(BaseModel):
    type: Literal["resumeRound"]


class MarkKoMessage(BaseModel):
    """Mauvaise réponse d'un joueur qui a buzzé (pendant la pause)."""

    type: Literal["markKo"]
    playerId: str


class ResetRoundMessage(BaseModel):
    type: Literal["resetRound"]


class AwardMessage(BaseModel):
    type: Literal["award"]
    playerId: str


class AdjustScoreMessage(BaseModel):
    """Correction manuelle du score par l'animateur : +1 ou -1 point."""

    type: Literal["adjustScore"]
    playerId: str
    delta: Literal[1, -1]


class ResetScoresMessage(BaseModel):
    type: Literal["resetScores"]


class NewGameMessage(BaseModel):
    type: Literal["newGame"]


class RemovePlayerMessage(BaseModel):
    """L'animateur retire un joueur de la partie (libère sa place)."""

    type: Literal["removePlayer"]
    playerId: str


class LogoutMessage(BaseModel):
    """L'animateur quitte la régie (bouton ou inactivité) : le rôle host est libéré."""

    type: Literal["logout"]


ClientMessage = RootModel[
    Annotated[
        HelloMessage
        | PingMessage
        | BuzzMessage
        | LeaveMessage
        | SetExpectedPlayersMessage
        | StartRoundMessage
        | EndRoundMessage
        | PauseRoundMessage
        | ResumeRoundMessage
        | MarkKoMessage
        | ResetRoundMessage
        | AwardMessage
        | AdjustScoreMessage
        | ResetScoresMessage
        | NewGameMessage
        | RemovePlayerMessage
        | LogoutMessage,
        Field(discriminator="type"),
    ]
]

# Messages réservés à l'animateur : un non-host reçoit {type:"error", code:"forbidden"}.
HOST_ONLY_TYPES = frozenset(
    {
        "setExpectedPlayers",
        "startRound",
        "endRound",
        "pauseRound",
        "resumeRound",
        "markKo",
        "resetRound",
        "award",
        "adjustScore",
        "resetScores",
        "newGame",
        "removePlayer",
        "logout",
    }
)

# ----- messages sortants (serveur -> client) --------------------------------


def welcome(role: str, state: dict, player_id: str | None = None, token: str | None = None) -> dict:
    msg = {"type": "welcome", "role": role, "state": state}
    if player_id is not None:
        msg["id"] = player_id
    if token is not None:
        msg["token"] = token
    return msg


def error(code: str, message: str) -> dict:
    return {"type": "error", "code": code, "message": message}


def pong(c: int, s: int) -> dict:
    return {"type": "pong", "c": c, "s": s}


def buzzes_message(lst: list[dict]) -> dict:
    return {"type": "buzzes", "list": lst}


def point_awarded(round_no: int, winner: dict) -> dict:
    """Annonce à tous (joueurs et animateur) du gagnant du point de la manche."""
    return {"type": "pointAwarded", "round": round_no, **winner}


def game_reset() -> dict:
    return {"type": "gameReset"}


def player_removed(player_id: str, name: str) -> dict:
    return {"type": "playerRemoved", "playerId": player_id, "name": name}


def left_game() -> dict:
    return {"type": "leftGame"}


def host_replaced() -> dict:
    return {"type": "hostReplaced"}


def logged_out() -> dict:
    return {"type": "loggedOut"}
