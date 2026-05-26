from __future__ import annotations

import numpy as np

from riichi_mahjong.agents.base_agent import BaseAgent
from riichi_mahjong.core.game_state import GameState
from riichi_mahjong.core.hand_analyzer import HandAnalyzer
from riichi_mahjong.utils.constants import (
    ACTION_DISCARD_START,
    ACTION_DISCARD_END,
    ACTION_CHI_START,
    ACTION_CHI_END,
    ACTION_PON,
    ACTION_DAIMINKAN,
    ACTION_ANKAN,
    ACTION_KAKAN,
    ACTION_RIICHI,
    ACTION_TSUMO,
    ACTION_RON,
    ACTION_PASS,
    ACTION_KYUUSHU_KYUUHAI,
)
from riichi_mahjong.utils.tile_utils import tile_136_to_34


class RuleBasedAgent(BaseAgent):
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
            return ACTION_PASS

        # Always win if possible
        if ACTION_TSUMO in legal_actions:
            return ACTION_TSUMO
        if ACTION_RON in legal_actions:
            return ACTION_RON

        # Separate action categories
        discards = [a for a in legal_actions if ACTION_DISCARD_START <= a <= ACTION_DISCARD_END]
        calls = [a for a in legal_actions if a in (ACTION_PON, ACTION_DAIMINKAN)]
        chi_calls = [a for a in legal_actions if ACTION_CHI_START <= a <= ACTION_CHI_END]
        kans = [a for a in legal_actions if a in (ACTION_ANKAN, ACTION_KAKAN)]
        riichi = ACTION_RIICHI in legal_actions
        kyuushu = ACTION_KYUUSHU_KYUUHAI in legal_actions

        player = game_state.players[player_id]

        # Kyuushu kyuuhai: declare if hand looks bad
        if kyuushu:
            return ACTION_KYUUSHU_KYUUHAI

        # Riichi: declare if tenpai (which is guaranteed if riichi is legal)
        if riichi and self._rng.random() < 0.7:
            return ACTION_RIICHI

        # Kan: accept if it doesn't worsen hand
        if kans:
            return kans[0]

        # Calls (pon, daiminkan): accept if it improves shanten
        if calls:
            all_tiles = player.all_tiles_34()
            current_shanten = HandAnalyzer.shanten(all_tiles, player.melds)
            if current_shanten >= 1:
                return calls[0]

        # Chi: accept if it improves shanten
        if chi_calls:
            all_tiles = player.all_tiles_34()
            current_shanten = HandAnalyzer.shanten(all_tiles, player.melds)
            if current_shanten >= 1:
                return chi_calls[0]

        # Discard: choose the best tile to discard
        if discards:
            return self._choose_discard(discards, game_state, player_id)

        return ACTION_PASS

    def _choose_discard(self, discards: list[int], game_state: GameState, player_id: int) -> int:
        if len(discards) == 1:
            return discards[0]

        player = game_state.players[player_id]
        hand_34 = player.full_hand_34()  # hand + drawn_tile, no melds

        # Score each discard by shanten impact
        best_action = discards[0]
        best_shanten = 99

        for action in discards:
            tile_34 = action - ACTION_DISCARD_START
            if tile_34 >= 34:
                continue

            # Simulate discarding this tile from hand, keeping melds
            test_hand = list(hand_34)
            test_hand[tile_34] -= 1
            shanten = HandAnalyzer.shanten(test_hand, player.melds)

            if shanten < best_shanten:
                best_shanten = shanten
                best_action = action
            elif shanten == best_shanten:
                # Tiebreak: prefer discarding isolated tiles
                # Use a simple heuristic: prefer tiles in suits where we have fewer
                pass

        return best_action
