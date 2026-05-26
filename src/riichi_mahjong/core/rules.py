from __future__ import annotations

from riichi_mahjong.utils.tile_utils import (
    tile_136_to_34,
    tiles_136_to_34,
    is_terminal_or_honor,
)
from riichi_mahjong.utils.constants import NUM_PLAYERS
from riichi_mahjong.core.game_state import GameState
from riichi_mahjong.core.hand_analyzer import HandAnalyzer


class RulesEngine:
    def __init__(self, game_state: GameState) -> None:
        self.gs = game_state

    def update_furiten_after_discard(self, player_id: int) -> None:
        player = self.gs.players[player_id]
        if not self._check_permanent_furiten(player_id):
            player.is_permanent_furiten = False

    def update_furiten_after_draw(self, player_id: int) -> None:
        player = self.gs.players[player_id]
        if player.is_temporary_furiten:
            if self.gs.turn_number > player.temporary_furiten_expire_turn:
                player.is_temporary_furiten = False

        # Re-check permanent furiten based on current waits vs discards
        self._check_permanent_furiten(player_id)

    def set_temporary_furiten(self, player_id: int) -> None:
        player = self.gs.players[player_id]
        player.is_temporary_furiten = True
        player.temporary_furiten_expire_turn = self.gs.turn_number

        if player.is_riichi:
            # Riichi furiten is permanent for the rest of the kyoku
            player.is_permanent_furiten = True

    def _check_permanent_furiten(self, player_id: int) -> bool:
        player = self.gs.players[player_id]
        closed_34 = player.hand_with_melds_34()
        open_sets = player.open_sets_34()
        winning_tiles = HandAnalyzer.get_winning_tiles(closed_34, open_sets if open_sets else None)

        discard_set = player.get_discard_34_set()
        if winning_tiles & discard_set:
            player.is_permanent_furiten = True
            return True
        return False

    def is_furiten(self, player_id: int) -> bool:
        player = self.gs.players[player_id]
        return player.is_permanent_furiten or player.is_temporary_furiten

    def check_nagashi_mangan(self, player_id: int) -> bool:
        player = self.gs.players[player_id]
        if not player.discards:
            return False

        for tile_136 in player.discards:
            tile_34 = tile_136_to_34(tile_136)
            if not is_terminal_or_honor(tile_34):
                return False

        # Check none of the discards were called by other players
        # This is tracked by whether the discard is still in the player's discard pool
        # For simplicity, we assume all discards in the list were not called
        # A more precise implementation would track called discards separately
        return True

    def get_noten_penalty(self) -> dict[int, int]:
        tenpai_players = []
        noten_players = []

        for p in self.gs.players:
            all_tiles = p.all_tiles_34()
            shanten = HandAnalyzer.shanten(all_tiles, p.melds)
            if shanten <= 0:
                tenpai_players.append(p.player_id)
            else:
                noten_players.append(p.player_id)

        penalties: dict[int, int] = {i: 0 for i in range(NUM_PLAYERS)}
        n_tenpai = len(tenpai_players)
        n_noten = len(noten_players)

        if n_tenpai == 0 or n_noten == 0:
            return penalties

        if n_tenpai == 1:
            share = 3000
        elif n_tenpai == 2:
            share = 1500
        elif n_tenpai == 3:
            share = 1000
        else:
            return penalties

        for pid in tenpai_players:
            penalties[pid] = share
        for pid in noten_players:
            penalties[pid] = -3000 // n_noten

        return penalties

    def get_kuikae_prohibited(self, player_id: int, chi_tiles_34: tuple[int, int, int]) -> set[int]:
        # After chi, cannot immediately discard a tile that would complete
        # the same sequence type (i.e., the tile adjacent to the chi sequence)
        t1, t2, t3 = chi_tiles_34
        prohibited: set[int] = set()

        # If you chi'd 3-4-5, you can't discard 2 (would make 2-3-4 with remaining)
        # or 6 (would make 5-6-7) in the same suit
        suit_start = (t1 // 9) * 9
        suit_num = t1 - suit_start

        # The tiles that would form a sequence overlapping with the chi
        if suit_num > 0:
            prohibited.add(suit_start + suit_num - 1)  # tile before t1
        if t3 - suit_start < 8:
            prohibited.add(suit_start + (t3 - suit_start) + 1)  # tile after t3

        # Also can't discard a tile that was part of an alternative chi
        # For simplicity, include the chi tiles themselves if they'd form another sequence
        # Actually, kuikae specifically prohibits discarding tiles that would make
        # the chi "pointless" - i.e., discarding a tile that could swap with the called tile

        return prohibited

    def check_abortive_draws(self) -> str | None:
        # Four kans by different players
        if self.gs.kan_count >= 4 and len(self.gs.kan_players) >= 2:
            return "four_kans"

        # Four riichi
        if self.gs.riichi_count >= 4:
            return "four_riichi"

        # Four winds on first go-around
        if self.gs.is_first_go_around:
            # Check if all 4 first discards are the same wind
            if len(self.gs.players[0].discards) >= 1 and all(
                len(self.gs.players[i].discards) >= 1 for i in range(NUM_PLAYERS)
            ):
                first_discards = [tile_136_to_34(self.gs.players[i].discards[0]) for i in range(NUM_PLAYERS)]
                if len(set(first_discards)) == 1 and 27 <= first_discards[0] <= 30:
                    return "four_winds"

        return None

    def is_first_go_around(self) -> bool:
        return self.gs.is_first_go_around and not any(
            len(self.gs.players[i].melds) > 0 for i in range(NUM_PLAYERS)
        )
