import numpy as np
import pytest

from riichi_mahjong.core.game_state import GameState
from riichi_mahjong.core.rules import RulesEngine


class TestRules:
    def test_noten_penalty_all_tenpai(self):
        gs = GameState()
        gs.reset_game()
        rules = RulesEngine(gs)
        penalties = rules.get_noten_penalty()
        total = sum(penalties.values())
        assert total == 0 or total == 3000  # depends on hands

    def test_is_first_go_around(self):
        gs = GameState()
        gs.reset_game()
        rules = RulesEngine(gs)
        assert rules.is_first_go_around()

    def test_check_abortive_none_initially(self):
        gs = GameState()
        gs.reset_game()
        rules = RulesEngine(gs)
        result = rules.check_abortive_draws()
        assert result is None
