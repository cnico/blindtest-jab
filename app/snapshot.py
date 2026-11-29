"""Snapshot JSON optionnel (data/state.json) — persistance sans base de données.

Écriture débouncée 1 s après chaque changement + à l'arrêt (SIGTERM -> arrêt gracieux
uvicorn -> lifespan). Rechargé au démarrage si présent et valide ; sinon serveur vide.
"""

import asyncio
import contextlib
import json
import os
from pathlib import Path

from .game import Game


class Snapshot:
    def __init__(self, path: str | os.PathLike):
        self.path = Path(path)
        self._task: asyncio.Task | None = None

    def load_into(self, game: Game) -> None:
        """Recharge l'état depuis le fichier ; fichier absent/invalide -> état vide."""
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            game.load_snapshot(data)
        except (OSError, ValueError, KeyError, TypeError):
            game.reset()  # pas de snapshot ou snapshot invalide : on démarre vide

    def save(self, game: Game) -> None:
        """Écriture atomique (fichier temporaire + rename)."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps(game.to_snapshot(), ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    def schedule(self, game: Game, delay: float = 1.0) -> None:
        """Programme un snapshot débouncé (1 s après le dernier changement)."""
        if self._task is not None and not self._task.done():
            self._task.cancel()
        self._task = asyncio.create_task(self._save_later(game, delay))

    async def _save_later(self, game: Game, delay: float) -> None:
        with contextlib.suppress(asyncio.CancelledError):
            await asyncio.sleep(delay)
            self.save(game)
