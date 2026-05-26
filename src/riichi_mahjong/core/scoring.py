from __future__ import annotations

from mahjong.meld import Meld
from mahjong.hand_calculating.hand import HandCalculator
from mahjong.hand_calculating.hand_config import HandConfig, OptionalRules
from mahjong.hand_calculating.hand_response import HandResponse
from mahjong.constants import EAST

from riichi_mahjong.utils.tile_utils import tile_136_to_34, tiles_136_to_34
from riichi_mahjong.utils.constants import NUM_PLAYERS, RIICHI_DEPOSIT
from riichi_mahjong.core.game_state import GameState


class ScoringEngine:
    def __init__(self, game_state: GameState) -> None:
        self.gs = game_state
        self.calculator = HandCalculator()
        self.optional_rules = OptionalRules(
            has_open_tanyao=True,
            has_aka_dora=True,
            has_double_yakuman=False,
            kazoe_limit=2,  # KAZOE_SANBAIMAN
            kiriage=False,
            fu_for_open_pinfu=False,
            fu_for_pinfu_tsumo=False,
            renhou_as_yakuman=False,
            has_daisharin=False,
            has_daichisei=False,
        )

    def score_tsumo(self, winner_id: int) -> dict:
        player = self.gs.players[winner_id]
        tiles_136 = player.full_hand_136()
        win_tile = player.drawn_tile
        if win_tile is None:
            return {"error": "no drawn tile"}

        config = self._build_hand_config(winner_id, is_tsumo=True)

        result = self.calculator.estimate_hand_value(
            tiles=tiles_136,
            win_tile=win_tile,
            melds=player.melds if player.melds else None,
            dora_indicators=self.gs.get_dora_indicators() or None,
            config=config,
            ura_dora_indicators=self.gs.get_ura_dora_indicators() if player.is_riichi else None,
        )

        if result.error:
            return {"error": result.error}

        transfers = self._compute_tsumo_transfers(winner_id, result)
        return {"hand_response": result, "transfers": transfers}

    def score_ron(self, winner_id: int, loser_id: int) -> dict:
        player = self.gs.players[winner_id]
        tiles_136 = player.full_hand_136()
        win_tile = self.gs.last_discard
        if win_tile is None:
            return {"error": "no discarded tile"}

        config = self._build_hand_config(winner_id, is_tsumo=False)

        result = self.calculator.estimate_hand_value(
            tiles=tiles_136,
            win_tile=win_tile,
            melds=player.melds if player.melds else None,
            dora_indicators=self.gs.get_dora_indicators() or None,
            config=config,
            ura_dora_indicators=self.gs.get_ura_dora_indicators() if player.is_riichi else None,
        )

        if result.error:
            return {"error": result.error}

        transfers = self._compute_ron_transfers(winner_id, loser_id, result)
        return {"hand_response": result, "transfers": transfers}

    def _build_hand_config(self, winner_id: int, is_tsumo: bool) -> HandConfig:
        player = self.gs.players[winner_id]
        is_dealer = self.gs.is_dealer(winner_id)

        config = HandConfig()
        config.is_tsumo = is_tsumo
        config.is_riichi = player.is_riichi
        config.is_daburu_riichi = player.is_double_riichi
        config.player_wind = self.gs.seat_wind(winner_id)
        config.round_wind = self.gs.round_wind
        config.options = self.optional_rules
        config.tsumi_number = self.gs.honba
        config.kyoutaku_number = self.gs.kyoutaku

        # Ippatsu: first turn after riichi with no calls
        if player.is_riichi and player.riichi_turn is not None:
            turns_since_riichi = self.gs.turn_number - player.riichi_turn
            if turns_since_riichi == 1:
                config.is_ippatsu = True

        # Rinshan: win on rinshan draw after kan
        # This is set externally by turn_manager when a kan leads to rinshan draw

        # Haitei: last tile from wall (tsumo)
        if is_tsumo and self.gs.wall.remaining == 0:
            config.is_haitei = True

        # Houtei: last discard (ron when wall is empty)
        if not is_tsumo and self.gs.wall.remaining == 0:
            config.is_houtei = True

        # Tenhou: dealer wins on first turn (tsumo)
        if is_dealer and is_tsumo and self.gs.turn_number == 0:
            config.is_tenhou = True

        # Chiihou: non-dealer wins on first turn (tsumo)
        if not is_dealer and is_tsumo and self.gs.turn_number == 0:
            config.is_chiihou = True

        return config

    def _compute_tsumo_transfers(self, winner_id: int, result: HandResponse) -> dict[int, int]:
        if result.cost is None:
            return {i: 0 for i in range(NUM_PLAYERS)}

        transfers: dict[int, int] = {i: 0 for i in range(NUM_PLAYERS)}
        is_dealer = self.gs.is_dealer(winner_id)

        if is_dealer:
            # Each player pays main amount
            payment = result.cost["main"]
            for i in range(NUM_PLAYERS):
                if i != winner_id:
                    transfers[i] = -payment
            transfers[winner_id] = payment * 3
        else:
            # Dealer pays main, others pay additional
            dealer_payment = result.cost["main"]
            other_payment = result.cost["additional"]
            for i in range(NUM_PLAYERS):
                if i == winner_id:
                    continue
                if self.gs.is_dealer(i):
                    transfers[i] = -dealer_payment
                else:
                    transfers[i] = -other_payment
            transfers[winner_id] = dealer_payment + other_payment * 2

        # Add honba bonus: 100 per honba from each player
        honba_per_player = self.gs.honba * 100
        if honba_per_player > 0:
            for i in range(NUM_PLAYERS):
                if i != winner_id:
                    transfers[i] -= honba_per_player
                    transfers[winner_id] += honba_per_player

        # Add riichi deposits
        if self.gs.kyoutaku > 0:
            transfers[winner_id] += self.gs.kyoutaku * RIICHI_DEPOSIT

        return transfers

    def _compute_ron_transfers(self, winner_id: int, loser_id: int, result: HandResponse) -> dict[int, int]:
        if result.cost is None:
            return {i: 0 for i in range(NUM_PLAYERS)}

        transfers: dict[int, int] = {i: 0 for i in range(NUM_PLAYERS)}
        payment = result.cost["main"]

        transfers[loser_id] = -payment
        transfers[winner_id] = payment

        # Add honba bonus: 100 per honba, all paid by loser
        honba_bonus = self.gs.honba * 300
        if honba_bonus > 0:
            transfers[loser_id] -= honba_bonus
            transfers[winner_id] += honba_bonus

        # Add riichi deposits
        if self.gs.kyoutaku > 0:
            transfers[winner_id] += self.gs.kyoutaku * RIICHI_DEPOSIT

        return transfers

    def apply_transfers(self, transfers: dict[int, int]) -> None:
        for player_id, delta in transfers.items():
            self.gs.players[player_id].score += delta
