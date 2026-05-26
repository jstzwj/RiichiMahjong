"""Pygame-based visual renderer for Riichi Mahjong Gymnasium environment."""

from __future__ import annotations

import os
import sys

import numpy as np
import pygame

from riichi_mahjong.core.game_state import GameState
from riichi_mahjong.core.player import PlayerState
from riichi_mahjong.utils.tile_utils import tile_136_to_34, is_red_five, dora_indicator_to_dora_34

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_ASSETS_DIR = os.path.join(os.path.dirname(__file__), "..", "assets", "tiles")

# Window layout
WINDOW_W = 1280
WINDOW_H = 800
BG_COLOR = (30, 100, 50)        # dark green mahjong table
BG_INNER = (40, 115, 60)
TEXT_COLOR = (255, 255, 255)
TEXT_DIM = (170, 170, 170)
HIGHLIGHT = (255, 220, 80)
SCORE_BG = (20, 70, 35)

# Tile sizes (original assets are 600x800, scaled at load time)
TILE_W = 48
TILE_H = 64
TILE_SMALL_W = 36
TILE_SMALL_H = 48

# Player positions (center anchor for hand area)
PLAYER_AREA = {
    0: {"hand_y": 690, "discard_y": 560, "melds_y": 690, "name_y": 760, "side": "bottom"},
    1: {"hand_x": 50, "discard_x": 200, "melds_x": 50, "name_x": 50, "side": "left"},
    2: {"hand_y": 50, "discard_y": 160, "melds_y": 50, "name_y": 20, "side": "top"},
    3: {"hand_x": 1200, "discard_x": 700, "melds_x": 1200, "name_x": 1200, "side": "right"},
}

# Mapping from 34-format tile index to sprite filename
_WIND_NAMES = ["Ton", "Nan", "Shaa", "Pei"]    # 東南西北
_DRAGON_NAMES = ["Haku", "Hatsu", "Chun"]       # 白發中


def _tile_34_to_filename(tile_34: int) -> str:
    """Return the PNG filename for a 34-format tile type."""
    if tile_34 < 9:
        return f"Man{tile_34 + 1}.png"
    elif tile_34 < 18:
        return f"Pin{tile_34 - 9 + 1}.png"
    elif tile_34 < 27:
        return f"Sou{tile_34 - 18 + 1}.png"
    else:
        idx = tile_34 - 27
        if idx < 4:
            return f"{_WIND_NAMES[idx]}.png"
        else:
            return f"{_DRAGON_NAMES[idx - 4]}.png"


# ---------------------------------------------------------------------------
# Sprite atlas
# ---------------------------------------------------------------------------

class TileAtlas:
    """Loads and caches all tile sprites."""

    def __init__(self, tile_w: int = TILE_W, tile_h: int = TILE_H,
                 small_w: int = TILE_SMALL_W, small_h: int = TILE_SMALL_H):
        self.tile_w = tile_w
        self.tile_h = tile_h
        self.small_w = small_w
        self.small_h = small_h

        # Normal tiles keyed by 34-format index
        self.normal: dict[int, pygame.Surface] = {}
        # Red-five variant
        self.red_five: dict[int, pygame.Surface] = {}
        # Back
        self.back: pygame.Surface | None = None
        # Small variants for discards
        self.normal_small: dict[int, pygame.Surface] = {}
        self.red_five_small: dict[int, pygame.Surface] = {}

        self._load()

    def _load_tile(self, path: str) -> pygame.Surface:
        """Load a PNG tile with alpha and scale to display size."""
        img = pygame.image.load(path).convert_alpha()
        if img.get_size() != (self.tile_w, self.tile_h):
            img = pygame.transform.smoothscale(img, (self.tile_w, self.tile_h))
        return img

    def _load(self):
        for tile_34 in range(34):
            fname = _tile_34_to_filename(tile_34)
            path = os.path.join(_ASSETS_DIR, fname)
            if not os.path.exists(path):
                continue

            img = self._load_tile(path)
            self.normal[tile_34] = img
            self.normal_small[tile_34] = pygame.transform.smoothscale(img, (self.small_w, self.small_h))

            # Red-five variant (only for 5m, 5p, 5s)
            if tile_34 in (4, 13, 22):
                dora_path = os.path.join(_ASSETS_DIR, fname.replace(".png", "-Dora.png"))
                if os.path.exists(dora_path):
                    img_r = self._load_tile(dora_path)
                    self.red_five[tile_34] = img_r
                    self.red_five_small[tile_34] = pygame.transform.smoothscale(img_r, (self.small_w, self.small_h))

        # Back tile
        back_path = os.path.join(_ASSETS_DIR, "Back.png")
        if os.path.exists(back_path):
            self.back = self._load_tile(back_path)

    def get_tile(self, tile_136: int, small: bool = False) -> pygame.Surface:
        """Get the sprite for a 136-format tile."""
        tile_34 = tile_136_to_34(tile_136)
        red = is_red_five(tile_136)

        if small:
            if red and tile_34 in self.red_five_small:
                return self.red_five_small[tile_34]
            return self.normal_small.get(tile_34, self.back)

        if red and tile_34 in self.red_five:
            return self.red_five[tile_34]
        return self.normal.get(tile_34, self.back)


# ---------------------------------------------------------------------------
# Renderer
# ---------------------------------------------------------------------------

class PygameRenderer:
    """Renders the game state using pygame."""

    def __init__(
        self,
        window_size: tuple[int, int] = (WINDOW_W, WINDOW_H),
        viewer: int = 0,
        show_all_hands: bool = False,
    ):
        pygame.init()
        self.screen = pygame.display.set_mode(window_size)
        pygame.display.set_caption("立直麻将 Riichi Mahjong")
        self.clock = pygame.time.Clock()
        self.viewer = viewer
        self.show_all_hands = show_all_hands

        self.atlas = TileAtlas()

        # Fonts
        self.font_large = pygame.font.SysFont("microsoftyahei", 24, bold=True)
        self.font_med = pygame.font.SysFont("microsoftyahei", 18)
        self.font_small = pygame.font.SysFont("microsoftyahei", 14)

    def render(self, gs: GameState) -> np.ndarray | None:
        """Render current game state. Returns RGB array if get_array is needed."""
        self.screen.fill(BG_COLOR)
        self._draw_table_center(gs)
        self._draw_info_bar(gs)

        for pid in range(4):
            self._draw_player(gs, pid)

        pygame.display.flip()
        self.clock.tick(60)

        return self._get_rgb_array()

    def _get_rgb_array(self) -> np.ndarray:
        """Return the current screen as an RGB numpy array (H, W, 3)."""
        arr = pygame.surfarray.array3d(self.screen)
        # pygame returns (W, H, 3), transpose to (H, W, 3)
        return np.transpose(arr, (1, 0, 2))

    # --- Drawing helpers ---

    def _draw_table_center(self, gs: GameState):
        """Draw the center area with dora indicators."""
        # Dora area
        dora_x = WINDOW_W // 2 - (len(gs.get_dora_indicators()) * (TILE_SMALL_W + 4)) // 2
        dora_y = WINDOW_H // 2 - 30

        label = self.font_med.render("宝牌", True, HIGHLIGHT)
        self.screen.blit(label, (dora_x - 50, dora_y + 10))

        for i, indicator in enumerate(gs.get_dora_indicators()):
            dora_34 = dora_indicator_to_dora_34(indicator)
            sprite = self.atlas.normal_small.get(dora_34)
            if sprite:
                x = dora_x + i * (TILE_SMALL_W + 4)
                self.screen.blit(sprite, (x, dora_y))

        # Round info below dora
        round_names = {27: "東", 28: "南"}
        rn = round_names.get(gs.round_wind, "?")
        honba_str = f" {gs.honba}本場" if gs.honba > 0 else ""
        kyoutaku_str = f" 供托×{gs.kyoutaku}" if gs.kyoutaku > 0 else ""
        info = f"{rn}{gs.kyoku_number}局{honba_str}{kyoutaku_str}"
        text = self.font_large.render(info, True, HIGHLIGHT)
        rect = text.get_rect(center=(WINDOW_W // 2, WINDOW_H // 2 + 50))
        self.screen.blit(text, rect)

        remaining = f"残{gs.wall.remaining}枚  巡{gs.turn_number}"
        text2 = self.font_small.render(remaining, True, TEXT_DIM)
        rect2 = text2.get_rect(center=(WINDOW_W // 2, WINDOW_H // 2 + 80))
        self.screen.blit(text2, rect2)

    def _draw_info_bar(self, gs: GameState):
        """Draw top info bar with scores."""
        bar_h = 28
        pygame.draw.rect(self.screen, SCORE_BG, (0, 0, WINDOW_W, bar_h))

        seat_names = ["東", "南", "西", "北"]
        seg_w = WINDOW_W // 4
        for pid in range(4):
            seat = seat_names[(pid - gs.dealer) % 4]
            dealer = "親" if gs.is_dealer(pid) else ""
            riichi = " 立直" if gs.players[pid].is_riichi else ""
            text = f"P{pid} {seat}{dealer} {gs.players[pid].score:,}{riichi}"
            color = HIGHLIGHT if gs.current_player == pid else TEXT_COLOR
            surf = self.font_small.render(text, True, color)
            self.screen.blit(surf, (pid * seg_w + 10, 5))

    def _draw_player(self, gs: GameState, pid: int):
        """Draw a single player's area."""
        player = gs.players[pid]
        is_viewer = (pid == self.viewer) or self.show_all_hands

        if pid == 0:
            self._draw_bottom(gs, player, is_viewer)
        elif pid == 1:
            self._draw_left(gs, player, is_viewer)
        elif pid == 2:
            self._draw_top(gs, player, is_viewer)
        elif pid == 3:
            self._draw_right(gs, player, is_viewer)

    def _draw_bottom(self, gs: GameState, player: PlayerState, show: bool):
        """Draw bottom player (viewer)."""
        # Hand tiles
        tiles = sorted(player.hand)
        total_w = len(tiles) * (TILE_W + 2)
        if player.drawn_tile is not None:
            total_w += 12  # gap for drawn tile
        start_x = WINDOW_W // 2 - total_w // 2
        y = 690

        # Highlight if current player
        if gs.current_player == player.player_id:
            pygame.draw.rect(self.screen, HIGHLIGHT, (start_x - 4, y - 2, total_w + 8, TILE_H + 4), 2, border_radius=4)

        for i, tile_136 in enumerate(tiles):
            sprite = self.atlas.get_tile(tile_136) if show else self.atlas.back
            if sprite:
                self.screen.blit(sprite, (start_x + i * (TILE_W + 2), y))

        if player.drawn_tile is not None and show:
            drawn_sprite = self.atlas.get_tile(player.drawn_tile)
            if drawn_sprite:
                dx = start_x + len(tiles) * (TILE_W + 2) + 12
                self.screen.blit(drawn_sprite, (dx, y))

        # Melds
        self._draw_melds(player, start_x, 640, horizontal=True)

        # Discards (6 per row)
        self._draw_discards(player, 310, 550, cols_per_row=12)

    def _draw_top(self, gs: GameState, player: PlayerState, show: bool):
        """Draw top player (对面)."""
        tiles = sorted(player.hand)
        total_w = len(tiles) * (TILE_W + 2)
        start_x = WINDOW_W // 2 - total_w // 2
        y = 40

        for i, tile_136 in enumerate(tiles):
            sprite = self.atlas.get_tile(tile_136) if show else self.atlas.back
            if sprite:
                self.screen.blit(sprite, (start_x + i * (TILE_W + 2), y))

        self._draw_melds(player, start_x, 110, horizontal=True)
        self._draw_discards(player, 310, 155, cols_per_row=12)

    def _draw_left(self, gs: GameState, player: PlayerState, show: bool):
        """Draw left player (上家)."""
        tiles = sorted(player.hand)
        total_h = len(tiles) * (TILE_W + 2)
        start_y = WINDOW_H // 2 - total_h // 2
        x = 30

        for i, tile_136 in enumerate(tiles):
            sprite = self.atlas.get_tile(tile_136) if show else self.atlas.back
            if sprite:
                # Rotate 90° for vertical display
                rotated = pygame.transform.rotate(sprite, 90)
                self.screen.blit(rotated, (x, start_y + i * (TILE_W + 2)))

        # Discards
        self._draw_discards(player, 180, 300, cols_per_row=6)

    def _draw_right(self, gs: GameState, player: PlayerState, show: bool):
        """Draw right player (下家)."""
        tiles = sorted(player.hand)
        total_h = len(tiles) * (TILE_W + 2)
        start_y = WINDOW_H // 2 - total_h // 2
        x = WINDOW_W - 30 - TILE_H

        for i, tile_136 in enumerate(tiles):
            sprite = self.atlas.get_tile(tile_136) if show else self.atlas.back
            if sprite:
                rotated = pygame.transform.rotate(sprite, -90)
                self.screen.blit(rotated, (x, start_y + i * (TILE_W + 2)))

        # Discards
        self._draw_discards(player, 760, 300, cols_per_row=6)

    def _draw_melds(self, player: PlayerState, start_x: int, y: int, horizontal: bool = True):
        """Draw melds for a player."""
        x = start_x
        for meld in player.melds:
            for t in meld.tiles:
                sprite = self.atlas.get_tile(t, small=True)
                if sprite:
                    self.screen.blit(sprite, (x, y))
                    x += TILE_SMALL_W + 1
            x += 6  # gap between melds

    def _draw_discards(self, player: PlayerState, start_x: int, start_y: int, cols_per_row: int = 12):
        """Draw discard pool."""
        for i, tile_136 in enumerate(player.discards):
            col = i % cols_per_row
            row = i // cols_per_row
            sprite = self.atlas.get_tile(tile_136, small=True)
            if sprite:
                x = start_x + col * (TILE_SMALL_W + 1)
                y = start_y + row * (TILE_SMALL_H + 1)
                self.screen.blit(sprite, (x, y))

    def close(self):
        pygame.quit()

    def should_quit(self) -> bool:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return True
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                return True
        return False
