import numpy as np
import pytest

from riichi_mahjong.core.game_state import GameState
from riichi_mahjong.core.scoring import ScoringEngine


class TestScoring:
    def test_scoring_engine_creation(self):
        gs = GameState()
        gs.reset_game()
        engine = ScoringEngine(gs)
        assert engine.optional_rules.has_open_tanyao is True
        assert engine.optional_rules.has_aka_dora is True
