from __future__ import annotations

import numpy as np
from gymnasium import spaces

from riichi_mahjong.utils.constants import NUM_ACTIONS
from riichi_mahjong.core.game_state import GameState
from riichi_mahjong.core.action import LegalActionCalculator


class ActionMask:
    @staticmethod
    def get_mask(game_state: GameState, player_id: int, legal_calc: LegalActionCalculator) -> np.ndarray:
        mask = np.zeros(NUM_ACTIONS, dtype=np.bool_)
        legal = legal_calc.get_legal_actions(player_id)
        for action_id in legal:
            if 0 <= action_id < NUM_ACTIONS:
                mask[action_id] = True
        return mask

    @staticmethod
    def get_mask_space() -> spaces.MultiBinary:
        return spaces.MultiBinary(NUM_ACTIONS)
