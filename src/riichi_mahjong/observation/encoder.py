from __future__ import annotations

import numpy as np
from gymnasium import spaces

from riichi_mahjong.utils.constants import (
    NUM_TILE_TYPES,
    NUM_PLAYERS,
    STARTING_SCORE,
    ROUND_WIND_EAST,
    ROUND_WIND_SOUTH,
)
from riichi_mahjong.utils.tile_utils import (
    tile_136_to_34,
    tiles_136_to_34,
    dora_indicator_to_dora_34,
)
from riichi_mahjong.core.game_state import GameState
from riichi_mahjong.core.hand_analyzer import HandAnalyzer


class ObservationEncoder:
    # Layout:
    # [0:34]      Own hand tile counts (normalized by 4)
    # [34:68]     Own hand tile binary
    # [68:204]    All discards: 4 players x 34 binary
    # [204:238]   Dora tiles (34 binary)
    # [238:242]   Meld counts per player / 4
    # [242:246]   Player scores / 100000
    # [246:250]   Riichi status (binary per player)
    # [250:254]   Seat winds / 3
    # [254:258]   Menzenchin status (binary per player)
    # [258:262]   Current player one-hot
    # [262:263]   Wall remaining / 70
    # [263:264]   Round wind (0 or 1)
    # [264:265]   Honba / 10
    # [265:266]   Kyoutaku / 4
    # [266:267]   Turn number / 70
    # [267:268]   Phase / 3
    # [268:302]   Winning tiles for own hand (34 binary)
    # [302:303]   Shanten number / 8
    # [303:307]   Furiten status per player (binary)
    # [307:311]   Drawn tile indicator per player (binary)
    OBS_SIZE = 311

    @property
    def observation_space(self) -> spaces.Box:
        return spaces.Box(low=0.0, high=1.0, shape=(self.OBS_SIZE,), dtype=np.float32)

    def encode(self, game_state: GameState, player_id: int) -> np.ndarray:
        obs = np.zeros(self.OBS_SIZE, dtype=np.float32)
        player = game_state.players[player_id]

        # Own hand tile counts (0-33)
        hand_34 = player.full_hand_34()
        obs[0:34] = np.array(hand_34, dtype=np.float32) / 4.0

        # Own hand tile binary (34-67)
        obs[34:68] = (np.array(hand_34, dtype=np.float32) > 0).astype(np.float32)

        # All discards (68-203): 4 players x 34 binary
        for pid in range(NUM_PLAYERS):
            offset = 68 + pid * 34
            discard_34 = tiles_136_to_34(game_state.players[pid].discards)
            obs[offset:offset + 34] = (np.array(discard_34, dtype=np.float32) > 0).astype(np.float32)

        # Dora tiles (204-237)
        dora_map = np.zeros(34, dtype=np.float32)
        for indicator in game_state.get_dora_indicators():
            dora_34 = dora_indicator_to_dora_34(indicator)
            dora_map[dora_34] = 1.0
        obs[204:238] = dora_map

        # Meld counts per player (238-241)
        for pid in range(NUM_PLAYERS):
            obs[238 + pid] = len(game_state.players[pid].melds) / 4.0

        # Player scores (242-245)
        for pid in range(NUM_PLAYERS):
            obs[242 + pid] = game_state.players[pid].score / 100000.0

        # Riichi status (246-249)
        for pid in range(NUM_PLAYERS):
            obs[246 + pid] = 1.0 if game_state.players[pid].is_riichi else 0.0

        # Seat winds (250-253)
        for pid in range(NUM_PLAYERS):
            obs[250 + pid] = ((pid - game_state.dealer) % 4) / 3.0

        # Menzenchin status (254-257)
        for pid in range(NUM_PLAYERS):
            obs[254 + pid] = 1.0 if game_state.players[pid].is_menzenchin else 0.0

        # Current player one-hot (258-261)
        obs[258 + game_state.current_player] = 1.0

        # Wall remaining (262)
        obs[262] = game_state.wall.remaining / 70.0

        # Round wind (263)
        obs[263] = 0.0 if game_state.round_wind == ROUND_WIND_EAST else 1.0

        # Honba count (264)
        obs[264] = game_state.honba / 10.0

        # Kyoutaku count (265)
        obs[265] = game_state.kyoutaku / 4.0

        # Turn number (266)
        obs[266] = game_state.turn_number / 70.0

        # Phase (267)
        obs[267] = game_state.phase / 3.0

        # Winning tiles for own hand (268-301)
        # Compute from 13-tile state (hand + melds, no drawn tile)
        closed_34 = player.hand_with_melds_34()
        open_sets = player.open_sets_34()
        winning = HandAnalyzer.get_winning_tiles(closed_34, open_sets if open_sets else None)
        for t in winning:
            obs[268 + t] = 1.0

        # Shanten number (302)
        all_tiles = player.all_tiles_34()
        shanten = HandAnalyzer.shanten(all_tiles, player.melds)
        obs[302] = shanten / 8.0

        # Furiten status (303-306)
        for pid in range(NUM_PLAYERS):
            p = game_state.players[pid]
            obs[303 + pid] = 1.0 if p.is_permanent_furiten or p.is_temporary_furiten else 0.0

        # Drawn tile indicator (307-310)
        for pid in range(NUM_PLAYERS):
            obs[307 + pid] = 1.0 if game_state.players[pid].drawn_tile is not None else 0.0

        return obs
