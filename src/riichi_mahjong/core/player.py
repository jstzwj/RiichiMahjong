from __future__ import annotations

from mahjong.meld import Meld

from riichi_mahjong.utils.tile_utils import tile_136_to_34, tiles_136_to_34


class PlayerState:
    def __init__(self, player_id: int) -> None:
        self.player_id = player_id
        self.hand: list[int] = []
        self.melds: list[Meld] = []
        self.discards: list[int] = []
        self.score: int = 25000
        self.is_riichi: bool = False
        self.is_double_riichi: bool = False
        self.riichi_turn: int | None = None
        self.is_menzenchin: bool = True
        self.drawn_tile: int | None = None  # tile just drawn (not yet in hand)

        # Furiten state
        self.is_permanent_furiten: bool = False
        self.is_temporary_furiten: bool = False
        self.temporary_furiten_expire_turn: int = -1

    def reset_hand(self) -> None:
        self.hand = []
        self.melds = []
        self.discards = []
        self.is_riichi = False
        self.is_double_riichi = False
        self.riichi_turn = None
        self.is_menzenchin = True
        self.drawn_tile = None
        self.is_permanent_furiten = False
        self.is_temporary_furiten = False
        self.temporary_furiten_expire_turn = -1

    def hand_34(self) -> list[int]:
        return tiles_136_to_34(self.hand)

    def hand_with_melds_34(self) -> list[int]:
        """13-tile state: hand + meld tiles, no drawn tile. For tenpai/winning tile checks."""
        counts = tiles_136_to_34(self.hand)
        for meld in self.melds:
            for t in meld.tiles:
                counts[tile_136_to_34(t)] += 1
        return counts

    def full_hand_34(self) -> list[int]:
        """Hand only (no meld tiles), including drawn tile."""
        tiles = list(self.hand)
        if self.drawn_tile is not None:
            tiles.append(self.drawn_tile)
        return tiles_136_to_34(tiles)

    def all_tiles_34(self) -> list[int]:
        """All tiles including meld tiles, for agari/shanten checking."""
        counts = tiles_136_to_34(self.hand)
        if self.drawn_tile is not None:
            counts[tile_136_to_34(self.drawn_tile)] += 1
        for meld in self.melds:
            for t in meld.tiles:
                counts[tile_136_to_34(t)] += 1
        return counts

    def full_hand_136(self) -> list[int]:
        tiles = list(self.hand)
        if self.drawn_tile is not None:
            tiles.append(self.drawn_tile)
        return tiles

    def open_sets_34(self) -> list[list[int]]:
        result = []
        for meld in self.melds:
            result.append([tile_136_to_34(t) for t in meld.tiles])
        return result

    def add_tile(self, tile: int) -> None:
        self.hand.append(tile)

    def remove_tile(self, tile: int) -> None:
        self.hand.remove(tile)

    def remove_tile_type(self, tile_34: int) -> int:
        for i, t in enumerate(self.hand):
            if tile_136_to_34(t) == tile_34:
                return self.hand.pop(i)
        raise ValueError(f"Tile type {tile_34} not found in hand")

    def has_tile_type(self, tile_34: int, count: int = 1) -> bool:
        return self.count_tile_type(tile_34) >= count

    def count_tile_type(self, tile_34: int) -> int:
        return sum(1 for t in self.hand if tile_136_to_34(t) == tile_34)

    def get_discard_34_set(self) -> set[int]:
        return {tile_136_to_34(t) for t in self.discards}

    def add_meld(self, meld: Meld) -> None:
        self.melds.append(meld)
        if meld.opened:
            self.is_menzenchin = False

    def declare_riichi(self, turn: int) -> None:
        self.is_riichi = True
        self.riichi_turn = turn

    def get_discardable_tile_types(self) -> list[int]:
        tile_types = set()
        for t in self.hand:
            tile_types.add(tile_136_to_34(t))
        if self.drawn_tile is not None:
            tile_types.add(tile_136_to_34(self.drawn_tile))
        return sorted(tile_types)
