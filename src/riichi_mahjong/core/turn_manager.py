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
    PHASE_GAME_OVER,
    NUM_PLAYERS,
    RIICHI_DEPOSIT,
)
from riichi_mahjong.utils.tile_utils import tile_136_to_34
from riichi_mahjong.core.game_state import GameState
from riichi_mahjong.core.action import LegalActionCalculator
from riichi_mahjong.core.rules import RulesEngine
from riichi_mahjong.core.scoring import ScoringEngine
from riichi_mahjong.core.hand_analyzer import HandAnalyzer


class TurnManager:
    def __init__(self, game_state: GameState) -> None:
        self.gs = game_state
        self.legal_calc = LegalActionCalculator(game_state)
        self.rules = RulesEngine(game_state)
        self.scoring = ScoringEngine(game_state)
        self._is_rinshan: bool = False
        self._after_chi_kuikae: set[int] = set()
        self._chankan_pending: bool = False
        self._chankan_tile_34: int = -1
        self._chankan_target: int = -1

    def start_kyoku(self) -> dict:
        self.legal_calc.clear_cache()
        self._is_rinshan = False
        self._after_chi_kuikae = set()
        self._chankan_pending = False

        return self._make_draw_phase(self.gs.dealer)

    def get_decision_point(self) -> dict:
        if self.gs.phase == PHASE_DRAW:
            player_id = self.gs.current_player
            legal = self.legal_calc.get_legal_actions(player_id)
            return self._response("draw", player_id, legal)
        elif self.gs.phase == PHASE_DISCARD_REACTION:
            return self._get_reaction_players()
        elif self.gs.phase == PHASE_AFTER_CALL:
            player_id = self.gs.current_player
            legal = self.legal_calc.get_legal_actions(player_id)
            return self._response("after_call", player_id, legal)
        elif self.gs.phase == PHASE_GAME_OVER:
            return {"phase": "game_over", "terminated": True}
        return {"phase": "game_over", "terminated": True}

    def execute_action(self, player_id: int, action_id: int) -> dict:
        self.legal_calc.clear_cache()

        if ACTION_DISCARD_START <= action_id <= ACTION_DISCARD_END:
            tile_34 = action_id - ACTION_DISCARD_START
            return self._execute_discard(player_id, tile_34)
        elif ACTION_CHI_START <= action_id <= ACTION_CHI_END:
            chi_option = action_id - ACTION_CHI_START
            return self._execute_chi(player_id, chi_option)
        elif action_id == ACTION_PON:
            return self._execute_pon(player_id)
        elif action_id == ACTION_DAIMINKAN:
            return self._execute_daiminkan(player_id)
        elif action_id == ACTION_ANKAN:
            return self._execute_ankan(player_id)
        elif action_id == ACTION_KAKAN:
            return self._execute_kakan(player_id)
        elif action_id == ACTION_RIICHI:
            return self._execute_riichi(player_id)
        elif action_id == ACTION_TSUMO:
            return self._execute_tsumo(player_id)
        elif action_id == ACTION_RON:
            return self._execute_ron(player_id)
        elif action_id == ACTION_PASS:
            return self._execute_pass(player_id)
        elif action_id == ACTION_KYUUSHU_KYUUHAI:
            return self._execute_kyuushu(player_id)
        else:
            return {"error": f"invalid action {action_id}"}

    # --- Action Execution ---

    def _execute_discard(self, player_id: int, tile_34: int) -> dict:
        player = self.gs.players[player_id]

        # Remove tile from hand or drawn_tile
        if player.drawn_tile is not None and tile_136_to_34(player.drawn_tile) == tile_34:
            discarded = player.drawn_tile
            player.drawn_tile = None
        else:
            discarded = player.remove_tile_type(tile_34)
            if player.drawn_tile is not None:
                player.hand.append(player.drawn_tile)
                player.drawn_tile = None

        player.discards.append(discarded)
        self.gs.last_discard = discarded
        self.gs.last_discard_player = player_id

        # Update furiten after discard
        self.rules.update_furiten_after_discard(player_id)

        # Check first go-around
        if self.gs.is_first_go_around:
            all_discarded = all(len(self.gs.players[i].discards) >= 1 for i in range(NUM_PLAYERS))
            if all_discarded:
                self.gs.is_first_go_around = False

        # Check abortive draws
        abortive = self.rules.check_abortive_draws()
        if abortive:
            return self._end_kyoku_abortive(abortive)

        # Check if wall is empty -> exhaustive draw or houtei
        if self.gs.wall.is_empty:
            self.gs.phase = PHASE_DISCARD_REACTION
            return self._get_reaction_players()

        # Go to reaction phase
        self.gs.phase = PHASE_DISCARD_REACTION
        return self._get_reaction_players()

    def _execute_chi(self, player_id: int, chi_option: int) -> dict:
        chi_tiles_34 = self.legal_calc.get_chi_meld_tiles(player_id, chi_option)
        if chi_tiles_34 is None:
            return {"error": "invalid chi option"}

        player = self.gs.players[player_id]
        discard_34 = tile_136_to_34(self.gs.last_discard)
        discard_136 = self.gs.last_discard

        # Remove last discard from discard pool
        self.gs.players[self.gs.last_discard_player].discards.pop()

        # Remove the two hand tiles
        hand_tiles_136 = []
        for t34 in chi_tiles_34:
            if t34 != discard_34:
                tile_136 = player.remove_tile_type(t34)
                hand_tiles_136.append(tile_136)

        # Create meld
        all_tiles = sorted(hand_tiles_136 + [discard_136])
        meld = Meld()
        meld.type = "chi"
        meld.tiles = tuple(all_tiles)
        meld.opened = True
        meld.called_tile = discard_136
        meld.who = player_id
        meld.from_who = self.gs.last_discard_player
        player.add_meld(meld)

        # Compute kuikae restrictions
        self._after_chi_kuikae = self.rules.get_kuikae_prohibited(player_id, chi_tiles_34)
        player._kuikae_prohibited = self._after_chi_kuikae

        self.gs.current_player = player_id
        self.gs.phase = PHASE_AFTER_CALL
        self.gs.is_first_go_around = False
        self.legal_calc.clear_cache()

        legal = self.legal_calc.get_legal_actions(player_id)
        return self._response("after_call", player_id, legal)

    def _execute_pon(self, player_id: int) -> dict:
        player = self.gs.players[player_id]
        discard_136 = self.gs.last_discard
        discard_34 = tile_136_to_34(discard_136)

        # Remove last discard from discard pool
        self.gs.players[self.gs.last_discard_player].discards.pop()

        # Remove 2 tiles from hand
        hand_tiles_136 = []
        for _ in range(2):
            tile_136 = player.remove_tile_type(discard_34)
            hand_tiles_136.append(tile_136)

        all_tiles = sorted(hand_tiles_136 + [discard_136])
        meld = Meld()
        meld.type = "pon"
        meld.tiles = tuple(all_tiles)
        meld.opened = True
        meld.called_tile = discard_136
        meld.who = player_id
        meld.from_who = self.gs.last_discard_player
        player.add_meld(meld)

        self.gs.current_player = player_id
        self.gs.phase = PHASE_AFTER_CALL
        self.gs.is_first_go_around = False
        self.legal_calc.clear_cache()

        legal = self.legal_calc.get_legal_actions(player_id)
        return self._response("after_call", player_id, legal)

    def _execute_daiminkan(self, player_id: int) -> dict:
        player = self.gs.players[player_id]
        discard_136 = self.gs.last_discard
        discard_34 = tile_136_to_34(discard_136)

        # Remove last discard from discard pool
        self.gs.players[self.gs.last_discard_player].discards.pop()

        # Remove 3 tiles from hand
        hand_tiles_136 = []
        for _ in range(3):
            tile_136 = player.remove_tile_type(discard_34)
            hand_tiles_136.append(tile_136)

        all_tiles = sorted(hand_tiles_136 + [discard_136])
        meld = Meld()
        meld.type = "kan"
        meld.tiles = tuple(all_tiles)
        meld.opened = True
        meld.called_tile = discard_136
        meld.who = player_id
        meld.from_who = self.gs.last_discard_player
        player.add_meld(meld)

        # Track kan
        self.gs.kan_count += 1
        self.gs.kan_players.add(player_id)

        # Check 4 kans abortive
        if self.gs.kan_count >= 4 and len(self.gs.kan_players) >= 2:
            return self._end_kyoku_abortive("four_kans")

        # Draw rinshan and flip dora
        rinshan = self.gs.wall.draw_rinshan()
        if rinshan is not None:
            self._is_rinshan = True
            player.drawn_tile = rinshan
            self.gs.wall.flip_dora_indicator()

        self.gs.current_player = player_id
        self.gs.phase = PHASE_DRAW
        self.legal_calc.clear_cache()

        legal = self.legal_calc.get_legal_actions(player_id)
        return self._response("draw", player_id, legal)

    def _execute_ankan(self, player_id: int) -> dict:
        player = self.gs.players[player_id]
        all_tiles = player.all_tiles_34()

        # Find which tile type has 4
        ankan_types = self.legal_calc._get_ankan_types(player_id)
        if not ankan_types:
            return {"error": "no valid ankan"}
        tile_34 = ankan_types[0]

        # Remove 4 tiles from hand (including drawn_tile if it matches)
        tiles_136 = []
        for _ in range(4):
            if player.drawn_tile is not None and tile_136_to_34(player.drawn_tile) == tile_34:
                tiles_136.append(player.drawn_tile)
                player.drawn_tile = None
            else:
                t = player.remove_tile_type(tile_34)
                tiles_136.append(t)

        meld = Meld()
        meld.type = "kan"
        meld.tiles = tuple(sorted(tiles_136))
        meld.opened = False  # Ankan is not open
        meld.called_tile = 0
        meld.who = player_id
        meld.from_who = player_id
        player.add_meld(meld)

        # Track kan
        self.gs.kan_count += 1
        self.gs.kan_players.add(player_id)

        # Check chankan (rob the kan) - only for kokushi
        # For ankan, only kokushi can rob
        # This is complex; simplified: skip chankan check for ankan

        # Check 4 kans
        if self.gs.kan_count >= 4 and len(self.gs.kan_players) >= 2:
            return self._end_kyoku_abortive("four_kans")

        # Draw rinshan and flip dora
        if player.drawn_tile is not None:
            player.hand.append(player.drawn_tile)
            player.drawn_tile = None

        rinshan = self.gs.wall.draw_rinshan()
        if rinshan is not None:
            self._is_rinshan = True
            player.drawn_tile = rinshan
            self.gs.wall.flip_dora_indicator()

        self.gs.phase = PHASE_DRAW
        self.legal_calc.clear_cache()

        legal = self.legal_calc.get_legal_actions(player_id)
        return self._response("draw", player_id, legal)

    def _execute_kakan(self, player_id: int) -> dict:
        player = self.gs.players[player_id]
        kakan_types = self.legal_calc._get_kakan_types(player_id)
        if not kakan_types:
            return {"error": "no valid kakan"}
        tile_34 = kakan_types[0]

        # Find the pon meld and upgrade it
        for i, meld in enumerate(player.melds):
            if meld.type == "pon" and tile_136_to_34(meld.tiles[0]) == tile_34:
                # Remove tile from hand or drawn_tile
                if player.drawn_tile is not None and tile_136_to_34(player.drawn_tile) == tile_34:
                    tile_136 = player.drawn_tile
                    player.drawn_tile = None
                else:
                    tile_136 = player.remove_tile_type(tile_34)

                # Upgrade to kakan
                new_tiles = list(meld.tiles) + [tile_136]
                new_meld = Meld()
                new_meld.type = "shouminkan"
                new_meld.tiles = tuple(sorted(new_tiles))
                new_meld.opened = True
                new_meld.called_tile = meld.called_tile
                new_meld.who = player_id
                new_meld.from_who = meld.from_who
                player.melds[i] = new_meld
                break

        # Track kan
        self.gs.kan_count += 1
        self.gs.kan_players.add(player_id)

        # Check for chankan (rob the added kan)
        # For now, simplified: no chankan check
        # TODO: implement chankan reaction phase

        # Check 4 kans
        if self.gs.kan_count >= 4 and len(self.gs.kan_players) >= 2:
            return self._end_kyoku_abortive("four_kans")

        # Draw rinshan and flip dora
        if player.drawn_tile is not None:
            player.hand.append(player.drawn_tile)
            player.drawn_tile = None

        rinshan = self.gs.wall.draw_rinshan()
        if rinshan is not None:
            self._is_rinshan = True
            player.drawn_tile = rinshan
            self.gs.wall.flip_dora_indicator()

        self.gs.phase = PHASE_DRAW
        self.legal_calc.clear_cache()

        legal = self.legal_calc.get_legal_actions(player_id)
        return self._response("draw", player_id, legal)

    def _execute_riichi(self, player_id: int) -> dict:
        player = self.gs.players[player_id]

        # Deposit 1000 points
        player.score -= RIICHI_DEPOSIT
        self.gs.kyoutaku += 1

        # Declare riichi
        player.declare_riichi(self.gs.turn_number)
        self.gs.riichi_count += 1

        # Check 4 riichi abortive
        if self.gs.riichi_count >= 4:
            return self._end_kyoku_abortive("four_riichi")

        # Riichi declaration doesn't discard yet - player must still choose discard
        # The action comes back as a discard in the next step
        # Actually, in our design, riichi is declared during draw phase
        # and the player still needs to discard
        legal = self.legal_calc.get_legal_actions(player_id)
        return self._response("draw", player_id, legal)

    def _execute_tsumo(self, player_id: int) -> dict:
        result = self.scoring.score_tsumo(player_id)

        if "error" in result and "transfers" not in result:
            # Can't score - treat as invalid
            return {"error": result["error"]}

        self.scoring.apply_transfers(result["transfers"])
        self.gs.winners = [player_id]
        self.gs.win_type = "tsumo"
        self.gs.kyoku_over = True

        # Clear kyoutaku
        self.gs.kyoutaku = 0

        return self._end_kyoku(result)

    def _execute_ron(self, player_id: int) -> dict:
        loser_id = self.gs.last_discard_player
        if loser_id is None:
            return {"error": "no discard to ron from"}

        # Check for triple ron
        # TODO: detect if 3 players ron simultaneously

        result = self.scoring.score_ron(player_id, loser_id)

        if "error" in result and "transfers" not in result:
            return {"error": result["error"]}

        self.scoring.apply_transfers(result["transfers"])
        self.gs.winners = [player_id]
        self.gs.win_type = "ron"
        self.gs.kyoku_over = True
        self.gs.kyoutaku = 0

        return self._end_kyoku(result)

    def _execute_pass(self, player_id: int) -> dict:
        # In reaction phase, if all players pass, advance to next player's draw
        # Check if all players have had a chance to react
        return self._advance_after_reaction(player_id)

    def _execute_kyuushu(self, player_id: int) -> dict:
        return self._end_kyoku_abortive("kyuushu_kyuuhai")

    # --- Phase Transitions ---

    def _make_draw_phase(self, player_id: int) -> dict:
        player = self.gs.players[player_id]

        if player.drawn_tile is None and not self._is_rinshan:
            # Draw from wall
            tile = self.gs.wall.draw()
            if tile is None:
                # Exhaustive draw
                return self._end_kyoku_exhaustive()
            player.drawn_tile = tile

        self._is_rinshan = False
        self.gs.current_player = player_id
        self.gs.phase = PHASE_DRAW

        # Update furiten after draw
        self.rules.update_furiten_after_draw(player_id)

        self.legal_calc.clear_cache()
        legal = self.legal_calc.get_legal_actions(player_id)
        return self._response("draw", player_id, legal)

    def _get_reaction_players(self) -> dict:
        # Priority: ron > pon/daiminkan > chi
        # Check each player (excluding discard player)
        discard_player = self.gs.last_discard_player

        # Collect all players who can react, in priority order
        ron_players = []
        pon_players = []
        chi_players = []
        kan_players = []

        for i in range(1, NUM_PLAYERS):
            pid = (discard_player + i) % NUM_PLAYERS
            legal = self.legal_calc.get_legal_actions(pid)
            if ACTION_RON in legal:
                ron_players.append(pid)
            if ACTION_PON in legal:
                pon_players.append(pid)
            if ACTION_DAIMINKAN in legal:
                kan_players.append(pid)
            if any(ACTION_CHI_START <= a <= ACTION_CHI_END for a in legal):
                chi_players.append(pid)

        # Triple ron check
        if len(ron_players) >= 3:
            return self._end_kyoku_abortive("triple_ron")

        if ron_players:
            pid = ron_players[0]
            legal = self.legal_calc.get_legal_actions(pid)
            return self._response("reaction", pid, legal)

        if pon_players or kan_players:
            pid = (pon_players + kan_players)[0]
            legal = self.legal_calc.get_legal_actions(pid)
            return self._response("reaction", pid, legal)

        if chi_players:
            pid = chi_players[0]
            legal = self.legal_calc.get_legal_actions(pid)
            return self._response("reaction", pid, legal)

        # No reactions - advance to next player draw
        next_player = self.gs.next_player(discard_player)
        self.gs.turn_number += 1
        return self._make_draw_phase(next_player)

    def _advance_after_reaction(self, passing_player: int) -> dict:
        # Check if there are more players who can react
        discard_player = self.gs.last_discard_player
        remaining = []

        for i in range(1, NUM_PLAYERS):
            pid = (discard_player + i) % NUM_PLAYERS
            if pid == passing_player:
                continue
            legal = self.legal_calc.get_legal_actions(pid)
            non_pass_actions = [a for a in legal if a != ACTION_PASS]
            if non_pass_actions:
                remaining.append(pid)

        if remaining:
            pid = remaining[0]
            legal = self.legal_calc.get_legal_actions(pid)
            return self._response("reaction", pid, legal)

        # All passed - next player draws
        next_player = self.gs.next_player(discard_player)
        self.gs.turn_number += 1
        return self._make_draw_phase(next_player)

    def _end_kyoku(self, result: dict) -> dict:
        self.gs.phase = PHASE_GAME_OVER
        self.gs.kyoku_over = True

        dealer_won = self.gs.dealer in self.gs.winners
        dealer_tenpai = False
        if self.gs.win_type in ("draw_abortive", "draw_exhaustive"):
            if self.gs.win_type == "draw_exhaustive":
                penalties = self.rules.get_noten_penalty()
                self.scoring.apply_transfers(penalties)
                all_tiles = self.gs.players[self.gs.dealer].all_tiles_34()
                dealer_tenpai = HandAnalyzer.shanten(all_tiles, self.gs.players[self.gs.dealer].melds) <= 0

        # For abortive draws, dealer always tenpai (renchan)
        if self.gs.win_type == "draw_abortive":
            dealer_tenpai = True

        self.gs.advance_round(dealer_won, dealer_tenpai)

        return {
            "phase": "game_over",
            "terminated": self.gs.game_over,
            "result": result,
            "winners": self.gs.winners,
            "win_type": self.gs.win_type,
        }

    def _end_kyoku_abortive(self, reason: str) -> dict:
        self.gs.win_type = "draw_abortive"
        return self._end_kyoku({"abortive_reason": reason})

    def _end_kyoku_exhaustive(self) -> dict:
        self.gs.win_type = "draw_exhaustive"
        return self._end_kyoku({"exhaustive": True})

    def _response(self, phase: str, player_id: int, legal_actions: list[int]) -> dict:
        return {
            "phase": phase,
            "player": player_id,
            "legal_actions": legal_actions,
            "terminated": False,
        }
