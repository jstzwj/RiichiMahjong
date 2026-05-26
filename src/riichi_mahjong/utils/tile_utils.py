from mahjong.tile import TilesConverter
from mahjong.constants import TERMINAL_INDICES, HONOR_INDICES
from riichi_mahjong.utils.constants import (
    AKA_DORAS,
    FIVE_RED_MAN,
    FIVE_RED_PIN,
    FIVE_RED_SOU,
)


def tile_136_to_34(tile_136: int) -> int:
    return tile_136 // 4


def tile_34_to_136(tile_34: int, hand_136: list[int]) -> int | None:
    for t in hand_136:
        if tile_136_to_34(t) == tile_34:
            return t
    return None


def tiles_136_to_34(tiles_136: list[int]) -> list[int]:
    counts = [0] * 34
    for t in tiles_136:
        counts[tile_136_to_34(t)] += 1
    return counts


def tiles_34_to_136_all(tile_34: int) -> list[int]:
    return [tile_34 * 4 + i for i in range(4)]


def is_red_five(tile_136: int) -> bool:
    return tile_136 in AKA_DORAS


def dora_indicator_to_dora_34(indicator_136: int) -> int:
    indicator_34 = tile_136_to_34(indicator_136)
    # Number suits: next in sequence, wrapping 9->1
    if indicator_34 < 27:
        suit_start = (indicator_34 // 9) * 9
        pos = indicator_34 - suit_start
        return suit_start + (pos + 1) % 9
    # Winds: East(27)>South(28)>West(29)>North(30)>East(27)
    elif indicator_34 < 31:
        return 27 + (indicator_34 - 27 + 1) % 4
    # Dragons: Haku(31)>Hatsu(32)>Chun(33)>Haku(31)
    else:
        return 31 + (indicator_34 - 31 + 1) % 3


def dora_indicator_to_dora_136(indicator_136: int) -> int:
    dora_34 = dora_indicator_to_dora_34(indicator_136)
    return dora_34 * 4  # first copy


def build_dora_count_map(dora_indicators_136: list[int]) -> list[int]:
    counts = [0] * 34
    for indicator in dora_indicators_136:
        dora_34 = dora_indicator_to_dora_34(indicator)
        counts[dora_34] += 1
    return counts


def is_terminal(tile_34: int) -> bool:
    return tile_34 in TERMINAL_INDICES


def is_honor(tile_34: int) -> bool:
    return tile_34 in HONOR_INDICES


def is_terminal_or_honor(tile_34: int) -> bool:
    return is_terminal(tile_34) or is_honor(tile_34)


def count_terminal_honor_kinds(hand_34: list[int]) -> int:
    count = 0
    for i in range(34):
        if is_terminal_or_honor(i) and hand_34[i] > 0:
            count += 1
    return count


def tile_to_string(tile_136: int) -> str:
    tile_34 = tile_136_to_34(tile_136)
    suits = "mpsz"
    if tile_34 < 9:
        num = tile_34 + 1
        return f"{num}m"
    elif tile_34 < 18:
        num = tile_34 - 9 + 1
        return f"{num}p"
    elif tile_34 < 27:
        num = tile_34 - 18 + 1
        return f"{num}s"
    else:
        winds = "东南西北"
        dragons = "白发中"
        idx = tile_34 - 27
        if idx < 4:
            return f"{winds[idx]}z"
        else:
            return f"{dragons[idx - 4]}z"


def hand_to_string(hand_136: list[int]) -> str:
    return " ".join(tile_to_string(t) for t in sorted(hand_136))
