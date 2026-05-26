import numpy as np
import pytest

from riichi_mahjong.core.game_state import GameState
from riichi_mahjong.utils.constants import (
    ROUND_WIND_EAST,
    ROUND_WIND_SOUTH,
    NUM_PLAYERS,
    STARTING_SCORE,
)


class TestGameState:
    def test_initial_state(self):
        gs = GameState(episode_scope="hanchan")
        assert gs.dealer == 0
        assert gs.round_wind == ROUND_WIND_EAST
        assert gs.kyoku_number == 1
        assert gs.honba == 0

    def test_reset_game(self):
        gs = GameState()
        gs.reset_game()
        assert gs.dealer == 0
        for p in gs.players:
            assert p.score == STARTING_SCORE

    def test_reset_kyoku_deals_tiles(self):
        gs = GameState()
        gs.seed(42)
        gs.reset_game()
        # Dealer should have drawn tile
        assert gs.players[gs.dealer].drawn_tile is not None
        # Each player should have 13 hand tiles
        for i in range(NUM_PLAYERS):
            if i == gs.dealer:
                assert len(gs.players[i].hand) == 13  # +1 in drawn_tile
            else:
                assert len(gs.players[i].hand) == 13

    def test_seat_wind(self):
        gs = GameState()
        gs.dealer = 0
        assert gs.seat_wind(0) == 27  # East
        assert gs.seat_wind(1) == 28  # South
        assert gs.seat_wind(2) == 29  # West
        assert gs.seat_wind(3) == 30  # North

    def test_next_player(self):
        gs = GameState()
        assert gs.next_player(0) == 1
        assert gs.next_player(3) == 0

    def test_is_dealer(self):
        gs = GameState()
        gs.dealer = 2
        assert gs.is_dealer(2)
        assert not gs.is_dealer(0)

    def test_advance_round_renchan(self):
        gs = GameState(episode_scope="hanchan")
        gs.reset_game()
        gs.dealer = 0
        result = gs.advance_round(dealer_won=True, dealer_tenpai=False)
        assert result is True  # game continues
        assert gs.dealer == 0  # same dealer
        assert gs.honba == 1

    def test_advance_round_rotation(self):
        gs = GameState(episode_scope="hanchan")
        gs.reset_game()
        gs.dealer = 0
        result = gs.advance_round(dealer_won=False, dealer_tenpai=False)
        assert result is True
        assert gs.dealer == 1
        assert gs.kyoku_number == 2
        assert gs.honba == 0

    def test_advance_round_to_south(self):
        gs = GameState(episode_scope="hanchan")
        gs.reset_game()
        gs.dealer = 3
        gs.kyoku_number = 4
        gs.round_wind = ROUND_WIND_EAST
        result = gs.advance_round(dealer_won=False, dealer_tenpai=False)
        assert gs.round_wind == ROUND_WIND_SOUTH
        assert gs.kyoku_number == 1

    def test_kyoku_scope_ends_after_one_hand(self):
        gs = GameState(episode_scope="kyoku")
        gs.reset_game()
        result = gs.advance_round(dealer_won=False, dealer_tenpai=False)
        assert result is False
        assert gs.game_over

    def test_tobashi(self):
        gs = GameState(episode_scope="hanchan")
        gs.reset_game()
        gs.players[0].score = -1000
        result = gs.advance_round(dealer_won=False, dealer_tenpai=False)
        assert gs.game_over

    def test_dora_indicators(self):
        gs = GameState()
        gs.seed(42)
        gs.reset_game()
        indicators = gs.get_dora_indicators()
        assert len(indicators) == 1
