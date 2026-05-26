import numpy as np
import pytest

from riichi_mahjong.core.game_state import GameState
from riichi_mahjong.core.action import LegalActionCalculator
from riichi_mahjong.utils.constants import (
    ACTION_DISCARD_START,
    ACTION_DISCARD_END,
    ACTION_TSUMO,
    ACTION_PASS,
    ACTION_RIICHI,
    PHASE_DRAW,
)


class TestLegalActions:
    def test_draw_phase_has_discards(self):
        gs = GameState()
        gs.seed(42)
        gs.reset_game()
        gs.phase = PHASE_DRAW
        gs.current_player = gs.dealer

        calc = LegalActionCalculator(gs)
        legal = calc.get_legal_actions(gs.dealer)
        # Should have at least some discard options
        discards = [a for a in legal if ACTION_DISCARD_START <= a <= ACTION_DISCARD_END]
        assert len(discards) > 0

    def test_reaction_phase_has_pass(self):
        gs = GameState()
        gs.seed(42)
        gs.reset_game()
        # Simulate a discard
        gs.phase = 1  # reaction
        gs.last_discard = gs.players[gs.dealer].drawn_tile
        gs.last_discard_player = gs.dealer
        gs.players[gs.dealer].drawn_tile = None

        calc = LegalActionCalculator(gs)
        other_player = (gs.dealer + 1) % 4
        legal = calc.get_legal_actions(other_player)
        assert ACTION_PASS in legal

    def test_action_mask_size(self):
        gs = GameState()
        gs.seed(42)
        gs.reset_game()
        gs.phase = PHASE_DRAW
        gs.current_player = gs.dealer

        calc = LegalActionCalculator(gs)
        mask = calc.get_action_mask(gs.dealer)
        assert len(mask) == 46

    def test_no_actions_for_wrong_player(self):
        gs = GameState()
        gs.seed(42)
        gs.reset_game()
        gs.phase = PHASE_DRAW
        gs.current_player = 0

        calc = LegalActionCalculator(gs)
        legal = calc.get_legal_actions(1)
        assert legal == []
