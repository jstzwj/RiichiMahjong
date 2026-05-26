from __future__ import annotations

from mahjong.agari import Agari
from mahjong.shanten import Shanten
from mahjong.meld import Meld

from riichi_mahjong.utils.tile_utils import tile_136_to_34, count_terminal_honor_kinds


class HandAnalyzer:
    _shanten = Shanten()

    @staticmethod
    def shanten(hand_34: list[int], melds: list[Meld] | None = None) -> int:
        if not melds:
            total = sum(hand_34)
            if total not in (1, 2, 4, 5, 7, 8, 10, 11, 13, 14):
                return 8  # worst case
            return HandAnalyzer._shanten.calculate_shanten(hand_34)

        # For hands with melds: subtract meld tiles from hand, compute shanten
        # on the remaining closed portion
        open_sets_34 = [[tile_136_to_34(t) for t in m.tiles] for m in melds]

        adjusted = list(hand_34)
        for meld_tiles in open_sets_34:
            for t in meld_tiles:
                adjusted[t] -= 1

        total = sum(adjusted)
        if total not in (1, 2, 4, 5, 7, 8, 10, 11, 13, 14):
            return 8  # worst case

        return HandAnalyzer._shanten.calculate_shanten(adjusted)

    @staticmethod
    def is_tenpai(hand_34: list[int], melds: list[Meld] | None = None) -> bool:
        return HandAnalyzer.shanten(hand_34, melds) == 0

    @staticmethod
    def is_agari(hand_34: list[int], open_sets_34: list[list[int]] | None = None) -> bool:
        total = sum(hand_34)
        if total not in (14,):
            return False
        return Agari.is_agari(hand_34, open_sets_34)

    @staticmethod
    def get_winning_tiles(hand_34: list[int], open_sets_34: list[list[int]] | None = None) -> set[int]:
        total = sum(hand_34)
        if total not in (1, 2, 4, 5, 7, 8, 10, 11, 13, 14):
            return set()
        winning = set()
        for tile_type in range(34):
            if hand_34[tile_type] >= 4:
                continue
            test_hand = list(hand_34)
            test_hand[tile_type] += 1
            if Agari.is_agari(test_hand, open_sets_34):
                winning.add(tile_type)
        return winning

    @staticmethod
    def get_winning_tiles_for_player(hand_34: list[int], melds: list[Meld] | None = None) -> set[int]:
        if not melds:
            return HandAnalyzer.get_winning_tiles(hand_34)

        open_sets_34 = [[tile_136_to_34(t) for t in m.tiles] for m in melds]
        adjusted = list(hand_34)
        for meld_tiles in open_sets_34:
            for t in meld_tiles:
                adjusted[t] -= 1
        return HandAnalyzer.get_winning_tiles(adjusted, open_sets_34)

    @staticmethod
    def can_kyuushu_kyuuhai(hand_34: list[int]) -> bool:
        return count_terminal_honor_kinds(hand_34) >= 9
