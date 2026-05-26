"""Terminal-based ANSI visualization for Riichi Mahjong games."""

from __future__ import annotations

from riichi_mahjong.core.game_state import GameState
from riichi_mahjong.core.player import PlayerState
from riichi_mahjong.utils.tile_utils import tile_136_to_34, is_red_five

# Unicode mahjong tile characters (U+1F000–U+1F02B)
# Using text fallback for terminals without emoji support

# ANSI color codes
RED = "\033[91m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
CYAN = "\033[96m"
MAGENTA = "\033[95m"
BOLD = "\033[1m"
DIM = "\033[2m"
RESET = "\033[0m"
BG_DARK = "\033[48;5;22m"   # dark green table
BG_TILE = "\033[48;5;230m"  # ivory tile
BG_DISCARD = "\033[48;5;253m"

# Suit symbols for display
SUIT_MAN = f"{RED}m{RESET}"
SUIT_PIN = f"{BLUE}p{RESET}"
SUIT_SOU = f"{GREEN}s{RESET}"
SUIT_HONOR = f"{MAGENTA}z{RESET}"

WIND_NAMES = ["東", "南", "西", "北"]
DRAGON_NAMES = ["白", "發", "中"]
SEAT_NAMES = ["東", "南", "西", "北"]


def tile_display(tile_136: int, compact: bool = False) -> str:
    """Return a colored display string for a tile."""
    tile_34 = tile_136_to_34(tile_136)
    is_red = is_red_five(tile_136)

    if tile_34 < 9:
        num = tile_34 + 1
        suit_c = RED
    elif tile_34 < 18:
        num = tile_34 - 9 + 1
        suit_c = BLUE
    elif tile_34 < 27:
        num = tile_34 - 18 + 1
        suit_c = GREEN
    else:
        idx = tile_34 - 27
        if idx < 4:
            num = WIND_NAMES[idx]
        else:
            num = DRAGON_NAMES[idx - 4]
        suit_c = MAGENTA

    if is_red:
        return f"{BOLD}{RED}{num}{RESET}"
    else:
        return f"{suit_c}{num}{RESET}"


def hand_display(player: PlayerState, show_tiles: bool = True) -> str:
    """Return a display string for a player's hand."""
    if not show_tiles:
        return f"{DIM}[{len(player.hand)}枚]{RESET}"

    tiles = sorted(player.hand)
    if player.drawn_tile is not None:
        hand_str = " ".join(tile_display(t) for t in tiles)
        drawn_str = f" {tile_display(player.drawn_tile)}"
        return hand_str + " " + drawn_str
    else:
        return " ".join(tile_display(t) for t in tiles)


def melds_display(player: PlayerState) -> str:
    """Return display string for player's melds."""
    if not player.melds:
        return ""

    parts = []
    for meld in player.melds:
        tiles_str = " ".join(tile_display(t) for t in meld.tiles)
        meld_type_map = {
            "chi": "吃",
            "pon": "碰",
            "kan": "杠",
            "shouminkan": "加杠",
        }
        label = meld_type_map.get(meld.type, meld.type)
        parts.append(f"[{tiles_str}]")

    return " ".join(parts)


def discards_display(player: PlayerState) -> str:
    """Return display string for player's discards."""
    if not player.discards:
        return f"{DIM}(空){RESET}"

    tiles_str = " ".join(tile_display(t) for t in player.discards)
    return tiles_str


def dora_display(gs: GameState) -> str:
    """Return display string for dora indicators."""
    from riichi_mahjong.utils.tile_utils import dora_indicator_to_dora_34

    parts = []
    for indicator in gs.get_dora_indicators():
        dora_34 = dora_indicator_to_dora_34(indicator)
        parts.append(tile_display(indicator))

    return " ".join(parts)


def render_game_state(
    gs: GameState,
    viewer: int = 0,
    show_all_hands: bool = False,
) -> str:
    """
    Render the full game state as a formatted terminal string.

    Args:
        gs: The game state.
        viewer: Which player's perspective to show (only affects hidden hands).
        show_all_hands: If True, show all hands (for debugging).

    Returns:
        Formatted string with ANSI color codes.
    """
    lines: list[str] = []

    # Header
    round_names = {27: "東", 28: "南"}
    round_name = round_names.get(gs.round_wind, "?")
    honba_str = f" {gs.honba}本場" if gs.honba > 0 else ""
    kyoutaku_str = f" 供托×{gs.kyoutaku}" if gs.kyoutaku > 0 else ""
    header = f"{BOLD}{BG_DARK}  {round_name}{gs.kyoku_number}局{honba_str}{kyoutaku_str}  残{gs.wall.remaining}枚  巡目{gs.turn_number}  {RESET}"
    lines.append(header)
    lines.append("")

    # Dora
    dora_str = dora_display(gs)
    lines.append(f"  {CYAN}宝牌表示{RESET}: {dora_str}")
    lines.append("")

    # Players (ordered: kamicha→toimen→shimocha relative to viewer)
    player_order = [(viewer + i) % 4 for i in range(4)]
    seat_labels = ["自", "下", "対", "上"]

    for idx, pid in enumerate(player_order):
        p = gs.players[pid]
        seat = SEAT_NAMES[(pid - gs.dealer) % 4]
        seat_label = seat_labels[idx]
        is_dealer = "親" if gs.is_dealer(pid) else ""
        riichi_str = f" {BOLD}{RED}立直{RESET}" if p.is_riichi else ""

        # Score
        score_str = f"{BOLD}{p.score:,}{RESET}"

        # Seat wind
        wind_str = f"{seat}{is_dealer}"

        # Player line
        marker = f"{YELLOW}▸ {RESET}" if gs.current_player == pid else "  "
        line = f"{marker}{wind_str} {seat_label} P{pid} {score_str}{riichi_str}"
        lines.append(line)

        # Hand
        show = show_all_hands or pid == viewer
        hand_str = hand_display(p, show_tiles=show)
        lines.append(f"    手牌: {hand_str}")

        # Melds
        melds_str = melds_display(p)
        if melds_str:
            lines.append(f"    副露: {melds_str}")

        # Discards (show first 6 + rest)
        discs = discards_display(p)
        lines.append(f"    河  : {discs}")
        lines.append("")

    return "\n".join(lines)


def render_compact(gs: GameState, viewer: int = 0) -> str:
    """Single-line compact display for quick monitoring."""
    round_names = {27: "東", 28: "南"}
    rn = round_names.get(gs.round_wind, "?")
    p = gs.players[viewer]
    hand = " ".join(tile_display(t) for t in sorted(p.hand))
    if p.drawn_tile is not None:
        hand += f" {tile_display(p.drawn_tile)}"
    melds = melds_display(p)
    dora = dora_display(gs)
    scores = " ".join(f"{gs.players[i].score}" for i in range(4))

    return f"[{rn}{gs.kyoku_number}] 手牌:{hand} 副露:{melds} 宝:{dora} 分数:{scores} 残:{gs.wall.remaining}"
