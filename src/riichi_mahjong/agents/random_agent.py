from __future__ import annotations

import numpy as np

from riichi_mahjong.agents.base_agent import BaseAgent
from riichi_mahjong.core.game_state import GameState
from riichi_mahjong.utils.constants import (
    ACTION_DISCARD_START,
    ACTION_TSUMO,
    ACTION_RON,
)


class RandomAgent(BaseAgent):
    def __init__(self, seed: int | None = None) -> None:
        self._rng = np.random.default_rng(seed)

    def choose_action(
        self,
        observation: np.ndarray,
        legal_actions: list[int],
        game_state: GameState,
        player_id: int,
    ) -> int:
        if not legal_actions:
            return 0

        # Always take winning actions
        if ACTION_TSUMO in legal_actions:
            return ACTION_TSUMO
        if ACTION_RON in legal_actions:
            return ACTION_RON

        # Otherwise random
        return int(self._rng.choice(legal_actions))
