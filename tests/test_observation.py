import numpy as np
import pytest

from riichi_mahjong.observation.encoder import ObservationEncoder
from riichi_mahjong.core.game_state import GameState
from riichi_mahjong.utils.constants import NUM_TILE_TYPES


class TestObservation:
    def test_observation_shape(self):
        gs = GameState()
        gs.seed(42)
        gs.reset_game()
        encoder = ObservationEncoder()
        obs = encoder.encode(gs, 0)
        assert obs.shape == (encoder.OBS_SIZE,)

    def test_observation_dtype(self):
        gs = GameState()
        gs.seed(42)
        gs.reset_game()
        encoder = ObservationEncoder()
        obs = encoder.encode(gs, 0)
        assert obs.dtype == np.float32

    def test_observation_bounds(self):
        gs = GameState()
        gs.seed(42)
        gs.reset_game()
        encoder = ObservationEncoder()
        obs = encoder.encode(gs, 0)
        assert obs.min() >= 0.0
        assert obs.max() <= 1.0

    def test_hand_encoding_correct(self):
        gs = GameState()
        gs.seed(42)
        gs.reset_game()
        encoder = ObservationEncoder()
        obs = encoder.encode(gs, 0)
        # First 34 values should be hand counts / 4
        hand_sum = obs[0:34].sum()
        assert hand_sum > 0  # Should have some tiles

    def test_observation_space_matches(self):
        encoder = ObservationEncoder()
        space = encoder.observation_space
        assert space.shape == (encoder.OBS_SIZE,)
