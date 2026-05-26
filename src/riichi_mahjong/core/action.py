from __future__ import annotations

from mahjong.meld import Meld

from riichi_mahjong.utils.constants import (
    ACTION_DISCARD_START,
    ACTION_DISCARD_END,
    ACTION_CHI_START,
    ACTION_CHI_END,
    ACTION_PON,
    ACTION_DAIMINKAN,
    ACTION_ANKAN,
    ACTION_KAKAN,
    ACTION_RIICHI,
    ACTION_TSUMO,
    ACTION_RON,
    ACTION_PASS,
    ACTION_KYUUSHU_KYUUHAI,
    PHASE_DRAW,
    PHASE_DISCARD_REACTION,
    PHASE_AFTER_CALL,
    NUM_PLAYERS,
    RIICHI_DEPOSIT,
)
from riichi_mahjong.utils.tile_utils import tile_136_to_34, tiles_136_to_34
from riichi_mahjong.core.game_state import GameState
from riichi_mahjong.core.hand_analyzer import HandAnalyzer


class LegalActionCalculator:
    def __init__(self, game_state: GameState) -> None:
        self.gs = game_state
        self._chi_options_cache: dict[int, list[tuple[int, int, int]]] = {}
        self._ankan_types_cache: list[int] | None = None
        self._kakan_types_cache: list[int] | None = None

    def clear_cache(self) -> None:
        self._chi_options_cache = {}
        self._ankan_types_cache = None
        self._kakan_types_cache = None

    def get_legal_actions(self, player_id: int) -> list[int]:
        phase = self.gs.phase
        if phase == PHASE_DRAW:
            return self._get_draw_phase_actions(player_id)
        elif phase == PHASE_DISCARD_REACTION:
            return self._get_reaction_phase_actions(player_id)
        elif phase == PHASE_AFTER_CALL:
            return self._get_after_call_actions(player_id)
        return []

    def get_action_mask(self, player_id: int) -> list[bool]:
        legal = set(self.get_legal_actions(player_id))
        return [i in legal for i in range(46)]

    # --- Draw Phase ---

    def _get_draw_phase_actions(self, player_id: int) -> list[int]:
        if self.gs.current_player != player_id:
            return []

        actions: list[int] = []

        # Discards
        discardable = self._get_legal_discards(player_id)
        actions.extend(discardable)

        player = self.gs.players[player_id]
        all_tiles = player.all_tiles_34()

        # Tsumo (self-draw win)
        open_sets = player.open_sets_34()
        if player.drawn_tile is not None:
            if HandAnalyzer.is_agari(all_tiles, open_sets if open_sets else None):
                actions.append(ACTION_TSUMO)

        # Ankan (concealed kan)
        ankan_types = self._get_ankan_types(player_id)
        for _ in ankan_types:
            actions.append(ACTION_ANKAN)

        # Kakan (added kan)
        kakan_types = self._get_kakan_types(player_id)
        for _ in kakan_types:
            actions.append(ACTION_KAKAN)

        # Riichi
        if self._can_riichi(player_id):
            actions.append(ACTION_RIICHI)

        # Kyuushu kyuuhai (9 terminals on first turn)
        if self._can_kyuushu_kyuuhai(player_id):
            actions.append(ACTION_KYUUSHU_KYUUHAI)

        return actions

    def _get_legal_discards(self, player_id: int) -> list[int]:
        player = self.gs.players[player_id]
        tile_types = player.get_discardable_tile_types()

        # After chi, enforce kuikae restriction
        if hasattr(player, '_kuikae_prohibited') and player._kuikae_prohibited:
            tile_types = [t for t in tile_types if t not in player._kuikae_prohibited]

        return [ACTION_DISCARD_START + t for t in tile_types]

    def _get_ankan_types(self, player_id: int) -> list[int]:
        if self._ankan_types_cache is not None:
            return self._ankan_types_cache

        player = self.gs.players[player_id]
        closed_34 = player.full_hand_34()  # hand + drawn_tile, no meld tiles
        ankan_types = [i for i in range(34) if closed_34[i] >= 4]

        # During riichi, only allow ankan that doesn't change waits
        if player.is_riichi:
            winning_before = HandAnalyzer.get_winning_tiles(closed_34, player.open_sets_34() or None)
            valid = []
            for tile_type in ankan_types:
                test_hand = list(closed_34)
                test_hand[tile_type] -= 4
                test_hand[tile_type] += 0  # kan removes 4, draws rinshan (unknown)
                # For simplicity during riichi, check that waits don't change
                # A proper check: remove the 4 tiles, check if winning tiles remain the same
                # This is approximate; a full check needs the rinshan draw
                winning_after = HandAnalyzer.get_winning_tiles(test_hand, player.open_sets_34() or None)
                # After ankan, the hand has 3 fewer tiles, so shanten differs
                # Actually, the wait should be the same set of tiles
                # Simplification: only allow ankan if the removed tiles don't affect waits
                if winning_before == winning_after:
                    valid.append(tile_type)
            ankan_types = valid

        self._ankan_types_cache = ankan_types
        return ankan_types

    def _get_kakan_types(self, player_id: int) -> list[int]:
        if self._kakan_types_cache is not None:
            return self._kakan_types_cache

        player = self.gs.players[player_id]
        closed_34 = player.full_hand_34()  # hand + drawn_tile only, no meld tiles
        kakan_types = []

        for meld in player.melds:
            if meld.type == "pon":
                meld_tile_34 = tile_136_to_34(meld.tiles[0])
                if closed_34[meld_tile_34] >= 1:
                    kakan_types.append(meld_tile_34)

        # During riichi, only allow kakan that doesn't change waits
        if player.is_riichi:
            # Simplification: allow all kakan during riichi for now
            pass

        self._kakan_types_cache = kakan_types
        return kakan_types

    def _can_riichi(self, player_id: int) -> bool:
        player = self.gs.players[player_id]
        if player.is_riichi:
            return False
        if not player.is_menzenchin:
            return False
        if player.score < RIICHI_DEPOSIT:
            return False
        if self.gs.wall.is_empty:
            return False

        all_tiles = player.all_tiles_34()
        # Must be tenpai
        return HandAnalyzer.shanten(all_tiles, player.melds) == 0

    def _can_kyuushu_kyuuhai(self, player_id: int) -> bool:
        # Only on first turn (before first discard)
        if self.gs.turn_number > 0:
            return False
        player = self.gs.players[player_id]
        if player.discards:
            return False
        hand_34 = player.all_tiles_34()
        return HandAnalyzer.can_kyuushu_kyuuhai(hand_34)

    # --- Reaction Phase ---

    def _get_reaction_phase_actions(self, player_id: int) -> list[int]:
        actions: list[int] = []

        last_discard = self.gs.last_discard
        if last_discard is None:
            return [ACTION_PASS]

        discard_34 = tile_136_to_34(last_discard)
        player = self.gs.players[player_id]

        # Ron
        if self._can_ron(player_id, last_discard):
            actions.append(ACTION_RON)

        # Pon
        if self._can_pon(player_id, discard_34):
            actions.append(ACTION_PON)

        # Daiminkan
        if self._can_daiminkan(player_id, discard_34):
            actions.append(ACTION_DAIMINKAN)

        # Chi (only from left player)
        discard_player = self.gs.last_discard_player
        if discard_player is not None and self.gs.previous_player(player_id) == discard_player:
            chi_options = self._get_chi_options(player_id, last_discard)
            if chi_options:
                for i in range(len(chi_options)):
                    actions.append(ACTION_CHI_START + i)

        # Pass is always available in reaction phase
        actions.append(ACTION_PASS)

        return actions

    def _can_ron(self, player_id: int, discarded_tile_136: int) -> bool:
        player = self.gs.players[player_id]

        # Check furiten
        if player.is_permanent_furiten:
            return False
        if player.is_temporary_furiten:
            return False

        discard_34 = tile_136_to_34(discarded_tile_136)
        all_tiles = player.all_tiles_34()
        all_tiles[discard_34] += 1
        open_sets = player.open_sets_34()

        is_win = HandAnalyzer.is_agari(all_tiles, open_sets if open_sets else None)
        return is_win

    def _can_pon(self, player_id: int, discard_34: int) -> bool:
        player = self.gs.players[player_id]
        if player.is_riichi:
            return False
        return player.count_tile_type(discard_34) >= 2

    def _can_daiminkan(self, player_id: int, discard_34: int) -> bool:
        player = self.gs.players[player_id]
        if player.is_riichi:
            return False
        # Need 3 copies of the tile in hand
        return player.count_tile_type(discard_34) >= 3

    def _get_chi_options(self, player_id: int, discarded_tile_136: int) -> list[tuple[int, int, int]]:
        discard_34 = tile_136_to_34(discarded_tile_136)

        # Only numbered suits can form sequences
        if discard_34 >= 27:
            return []

        # Determine which suit (0-8 man, 9-17 pin, 18-26 sou)
        suit_start = (discard_34 // 9) * 9
        suit_num = discard_34 - suit_start  # 0-8 within suit
        hand_34 = self.gs.players[player_id].hand_34()

        options: list[tuple[int, int, int]] = []

        # Try each possible sequence containing the discarded tile
        for offset in range(-2, 1):
            low = suit_num + offset
            if low < 0 or low + 2 > 8:
                continue
            t1 = suit_start + low
            t2 = suit_start + low + 1
            t3 = suit_start + low + 2

            # The discarded tile must be one of t1, t2, t3
            if discard_34 not in (t1, t2, t3):
                continue

            # Check hand has the other two tiles
            others = [t for t in (t1, t2, t3) if t != discard_34]
            if hand_34[others[0]] >= 1 and hand_34[others[1]] >= 1:
                options.append((t1, t2, t3))

        self._chi_options_cache[player_id] = options
        return options

    def get_chi_meld_tiles(self, player_id: int, chi_option_index: int) -> tuple[int, int, int] | None:
        options = self._chi_options_cache.get(player_id, [])
        if 0 <= chi_option_index < len(options):
            return options[chi_option_index]
        return None

    # --- After Call Phase ---

    def _get_after_call_actions(self, player_id: int) -> list[int]:
        return self._get_legal_discards(player_id)
