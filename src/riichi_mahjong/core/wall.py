from __future__ import annotations

import numpy as np

from riichi_mahjong.utils.constants import (
    NUM_TILES,
    DEAD_WALL_SIZE,
    RINSHAN_TILES,
    MAX_KANS,
    FIVE_RED_MAN,
    FIVE_RED_PIN,
    FIVE_RED_SOU,
)
from riichi_mahjong.utils.tile_utils import tile_136_to_34


class Wall:
    def __init__(self, rng: np.random.Generator) -> None:
        self._rng = rng
        self._tiles: list[int] = []
        self._draw_index: int = 0
        self._rinshan_index: int = 0
        self._dora_count: int = 0
        self.dora_indicators: list[int] = []
        self.ura_dora_indicators: list[int] = []

    def reset(self) -> None:
        # Build 136 tiles. For each tile type (0-33), 4 copies at indices type*4..type*4+3.
        # Red fives: use specific indices 16 (5m), 52 (5p), 88 (5s) as the "red" copy.
        self._tiles = list(range(NUM_TILES))
        self._rng.shuffle(self._tiles)

        # Dead wall is the last 14 tiles. Layout within dead wall (back to front):
        #   [rinshan_0, rinshan_1, rinshan_2, rinshan_3,
        #    ura_0, dora_0, ura_1, dora_1, ura_2, dora_2, ura_3, dora_3, pad, pad]
        # We draw from the live wall (front). Rinshan from dead wall start.
        self._draw_index = 0
        self._rinshan_index = 0
        self._dora_count = 0
        self.dora_indicators = []
        self.ura_dora_indicators = []

        # Flip initial dora indicator
        self._flip_dora()

    def deal(self, count: int) -> list[int]:
        tiles = self._tiles[self._draw_index : self._draw_index + count]
        self._draw_index += count
        return list(tiles)

    def draw(self) -> int | None:
        if self._draw_index >= len(self._tiles) - DEAD_WALL_SIZE:
            return None
        tile = self._tiles[self._draw_index]
        self._draw_index += 1
        return tile

    def draw_rinshan(self) -> int | None:
        if self._rinshan_index >= RINSHAN_TILES:
            return None
        # Rinshan tiles are at the beginning of the dead wall
        dead_wall_start = len(self._tiles) - DEAD_WALL_SIZE
        tile = self._tiles[dead_wall_start + self._rinshan_index]
        self._rinshan_index += 1
        return tile

    def flip_dora_indicator(self) -> None:
        self._flip_dora()

    def _flip_dora(self) -> None:
        if self._dora_count >= MAX_KANS + 1:  # initial + up to 4 from kans
            return
        dead_wall_start = len(self._tiles) - DEAD_WALL_SIZE
        # Dora indicators at positions: 4+1, 4+3, 4+5, 4+7 (0-indexed from dead wall start)
        # After rinshan (4 tiles), dora/ura pairs
        dora_pos = dead_wall_start + RINSHAN_TILES + 1 + self._dora_count * 2
        ura_pos = dora_pos - 1
        self.dora_indicators.append(self._tiles[dora_pos])
        self.ura_dora_indicators.append(self._tiles[ura_pos])
        self._dora_count += 1

    @property
    def remaining(self) -> int:
        return len(self._tiles) - DEAD_WALL_SIZE - self._draw_index

    @property
    def is_empty(self) -> bool:
        return self.remaining <= 0

    @property
    def rinshan_remaining(self) -> int:
        return RINSHAN_TILES - self._rinshan_index
