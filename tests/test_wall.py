import numpy as np
import pytest

from riichi_mahjong.core.wall import Wall
from riichi_mahjong.utils.constants import NUM_TILES, DEAD_WALL_SIZE, RINSHAN_TILES


class TestWall:
    def test_wall_has_136_tiles(self):
        rng = np.random.default_rng(42)
        wall = Wall(rng)
        wall.reset()
        assert len(wall._tiles) == NUM_TILES

    def test_all_tiles_unique(self):
        rng = np.random.default_rng(42)
        wall = Wall(rng)
        wall.reset()
        assert len(set(wall._tiles)) == NUM_TILES

    def test_deterministic_with_seed(self):
        rng1 = np.random.default_rng(42)
        wall1 = Wall(rng1)
        wall1.reset()

        rng2 = np.random.default_rng(42)
        wall2 = Wall(rng2)
        wall2.reset()

        assert wall1._tiles == wall2._tiles

    def test_deal_correct_count(self):
        rng = np.random.default_rng(42)
        wall = Wall(rng)
        wall.reset()
        tiles = wall.deal(14)
        assert len(tiles) == 14

    def test_draw_decreases_remaining(self):
        rng = np.random.default_rng(42)
        wall = Wall(rng)
        wall.reset()
        initial = wall.remaining
        wall.draw()
        assert wall.remaining == initial - 1

    def test_draw_returns_none_when_empty(self):
        rng = np.random.default_rng(42)
        wall = Wall(rng)
        wall.reset()
        # Draw all tiles
        for _ in range(NUM_TILES - DEAD_WALL_SIZE):
            wall.draw()
        assert wall.is_empty
        assert wall.draw() is None

    def test_rinshan_draw(self):
        rng = np.random.default_rng(42)
        wall = Wall(rng)
        wall.reset()
        tile = wall.draw_rinshan()
        assert tile is not None
        assert wall.rinshan_remaining == RINSHAN_TILES - 1

    def test_rinshan_exhausts_after_4(self):
        rng = np.random.default_rng(42)
        wall = Wall(rng)
        wall.reset()
        for _ in range(4):
            assert wall.draw_rinshan() is not None
        assert wall.draw_rinshan() is None

    def test_dora_indicators_after_reset(self):
        rng = np.random.default_rng(42)
        wall = Wall(rng)
        wall.reset()
        assert len(wall.dora_indicators) == 1
        assert len(wall.ura_dora_indicators) == 1

    def test_flip_dora_after_kan(self):
        rng = np.random.default_rng(42)
        wall = Wall(rng)
        wall.reset()
        assert len(wall.dora_indicators) == 1
        wall.flip_dora_indicator()
        assert len(wall.dora_indicators) == 2

    def test_max_4_dora_indicators(self):
        rng = np.random.default_rng(42)
        wall = Wall(rng)
        wall.reset()
        assert len(wall.dora_indicators) == 1  # initial
        for _ in range(5):
            wall.flip_dora_indicator()
        # Should have at most 5 (1 initial + 4 from kans = MAX_KANS total dora flips)
        assert len(wall.dora_indicators) == 5
