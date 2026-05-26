from __future__ import annotations

from abc import ABC, abstractmethod
import numpy as np

from riichi_mahjong.core.game_state import GameState


class BaseAgent(ABC):
    @abstractmethod
    def choose_action(
        self,
        observation: np.ndarray,
        legal_actions: list[int],
        game_state: GameState,
        player_id: int,
    ) -> int:
        ...
