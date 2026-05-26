from __future__ import annotations

import numpy as np

from riichi_mahjong.utils.constants import (
    NUM_PLAYERS,
    STARTING_SCORE,
    ROUND_WIND_EAST,
    ROUND_WIND_SOUTH,
)
from riichi_mahjong.core.wall import Wall
from riichi_mahjong.core.player import PlayerState
from riichi_mahjong.utils.tile_utils import tile_136_to_34


class GameState:
    def __init__(
        self,
        episode_scope: str = "hanchan",
    ) -> None:
        self.episode_scope = episode_scope
        self.rng: np.random.Generator = np.random.default_rng()
        self.wall = Wall(self.rng)
        self.players = [PlayerState(i) for i in range(NUM_PLAYERS)]
        self.dealer: int = 0
        self.round_wind: int = ROUND_WIND_EAST
        self.kyoku_number: int = 1  # 1-4 within the round
        self.honba: int = 0
        self.kyoutaku: int = 0  # riichi deposits on table
        self.current_player: int = 0
        self.turn_number: int = 0
        self.phase: int = 0
        self.last_discard: int | None = None
        self.last_discard_player: int | None = None
        self.is_first_go_around: bool = True
        self.first_turn_complete: bool = False
        self.kan_count: int = 0
        self.kan_players: set[int] = set()
        self.riichi_count: int = 0
        self.game_over: bool = False
        self.kyoku_over: bool = False
        self.winners: list[int] = []
        self.win_type: str | None = None  # "tsumo", "ron", "draw_abortive", "draw_exhaustive"

        # Track initial scores for reward computation
        self.initial_scores: list[int] = [STARTING_SCORE] * NUM_PLAYERS

    def seed(self, seed: int | None) -> None:
        self.rng = np.random.default_rng(seed)
        self.wall = Wall(self.rng)

    def reset_game(self) -> None:
        self.dealer = 0
        self.round_wind = ROUND_WIND_EAST
        self.kyoku_number = 1
        self.honba = 0
        self.kyoutaku = 0
        self.game_over = False
        self.initial_scores = [STARTING_SCORE] * NUM_PLAYERS
        for p in self.players:
            p.score = STARTING_SCORE
        self.reset_kyoku()

    def reset_kyoku(self) -> None:
        self.wall.reset()
        self.kyoku_over = False
        self.winners = []
        self.win_type = None
        self.turn_number = 0
        self.current_player = self.dealer
        self.phase = 0
        self.last_discard = None
        self.last_discard_player = None
        self.is_first_go_around = True
        self.first_turn_complete = False
        self.kan_count = 0
        self.kan_players = set()
        self.riichi_count = 0

        for p in self.players:
            p.reset_hand()

        # Deal tiles: dealer gets 14, others get 13
        # Standard deal order: 4 tiles each for 3 rounds, then 1 each
        for _ in range(3):
            for i in range(NUM_PLAYERS):
                tiles = self.wall.deal(4)
                self.players[(self.dealer + i) % NUM_PLAYERS].hand.extend(tiles)

        for i in range(NUM_PLAYERS):
            tile = self.wall.deal(1)
            self.players[(self.dealer + i) % NUM_PLAYERS].hand.append(tile[0])

        # Dealer draws one extra to have 14
        drawn = self.wall.draw()
        self.players[self.dealer].drawn_tile = drawn

    def seat_wind(self, player_id: int) -> int:
        return 27 + (player_id - self.dealer) % 4

    def next_player(self, player_id: int) -> int:
        return (player_id + 1) % NUM_PLAYERS

    def previous_player(self, player_id: int) -> int:
        return (player_id - 1) % NUM_PLAYERS

    def is_dealer(self, player_id: int) -> bool:
        return player_id == self.dealer

    def advance_round(self, dealer_won: bool, dealer_tenpai: bool) -> bool:
        # renchan if dealer won, or exhaustive draw with dealer tenpai, or abortive draw
        is_renchan = dealer_won or dealer_tenpai

        if is_renchan:
            self.honba += 1
        else:
            self.honba = 0
            self.kyoutaku = 0
            # Advance dealer
            self.dealer = self.next_player(self.dealer)
            self.kyoku_number += 1
            if self.kyoku_number > 4:
                self.kyoku_number = 1
                if self.round_wind == ROUND_WIND_EAST:
                    self.round_wind = ROUND_WIND_SOUTH
                else:
                    # Game end for hanchan (south 4 done)
                    if self.episode_scope == "hanchan":
                        self.game_over = True
                        return False
                    # For kyoku scope this shouldn't happen
                    self.game_over = True
                    return False

        # Check if game should end for kyoku scope
        if self.episode_scope == "kyoku" and self.honba == 0 and not is_renchan:
            self.game_over = True
            return False
        elif self.episode_scope == "kyoku":
            # kyoku scope: even renchan counts as new episode
            pass

        # Check if any player has negative score (tobashi)
        for p in self.players:
            if p.score < 0:
                self.game_over = True
                return False

        # Check for west extension in hanchan
        if self.episode_scope == "hanchan":
            if self.round_wind == ROUND_WIND_SOUTH and self.kyoku_number == 4:
                # Check if anyone is above starting score
                if self.game_over:
                    return False
                # South 4 is the last round; game ends
                # But if no one is above 30k, we might extend
                # For simplicity, end the game here
                # TODO: West extension if needed

        return not self.game_over

    def get_dora_indicators(self) -> list[int]:
        return self.wall.dora_indicators

    def get_ura_dora_indicators(self) -> list[int]:
        return self.wall.ura_dora_indicators

    def get_all_discard_pools(self) -> list[list[int]]:
        return [p.discards for p in self.players]
