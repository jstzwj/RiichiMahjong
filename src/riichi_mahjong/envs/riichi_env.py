from __future__ import annotations

import gymnasium
from gymnasium import spaces
import numpy as np

from riichi_mahjong.utils.constants import (
    NUM_ACTIONS,
    STARTING_SCORE,
    PHASE_GAME_OVER,
    ACTION_PASS,
)
from riichi_mahjong.core.game_state import GameState
from riichi_mahjong.core.turn_manager import TurnManager
from riichi_mahjong.observation.encoder import ObservationEncoder
from riichi_mahjong.observation.action_mask import ActionMask
from riichi_mahjong.agents.base_agent import BaseAgent
from riichi_mahjong.agents.rule_based import RuleBasedAgent


class RiichiMahjongEnv(gymnasium.Env):
    metadata = {"render_modes": ["human", "ansi", "full", "rgb_array", "pygame"]}

    def __init__(
        self,
        episode_scope: str = "hanchan",
        agent_players: list[int] | None = None,
        opponent_type: str = "rule_based",
        render_mode: str | None = None,
        viewer: int | None = None,
        show_all_hands: bool = False,
    ) -> None:
        super().__init__()
        self.episode_scope = episode_scope
        self.agent_players = agent_players or [0]
        self.opponent_type = opponent_type
        self.render_mode = render_mode
        self.viewer = viewer if viewer is not None else self.agent_players[0]
        self.show_all_hands = show_all_hands
        self._pygame_renderer = None

        self._game_state = GameState(episode_scope=episode_scope)
        self._turn_manager: TurnManager | None = None
        self._encoder = ObservationEncoder()
        self._agents: dict[int, BaseAgent] = {}
        self._current_decision: dict | None = None
        self._current_agent_player: int | None = None
        self._prev_scores: list[int] = [STARTING_SCORE] * 4
        self._step_count: int = 0

        # Create opponent agents
        for i in range(4):
            if i not in self.agent_players:
                self._agents[i] = RuleBasedAgent()

        # Spaces
        self.observation_space = self._encoder.observation_space
        self.action_space = spaces.Discrete(NUM_ACTIONS)

    def reset(self, seed: int | None = None, options: dict | None = None) -> tuple[np.ndarray, dict]:
        super().reset(seed=seed)
        if seed is not None:
            self._game_state.seed(seed)

        self._game_state.reset_game()
        self._turn_manager = TurnManager(self._game_state)
        self._prev_scores = [p.score for p in self._game_state.players]
        self._step_count = 0

        # Start the kyoku
        self._current_decision = self._turn_manager.start_kyoku()

        # Run until an agent player needs to act
        result = self._run_until_agent_turn()
        if result is not None:
            obs, info = result
            return obs, info

        # Game ended immediately (shouldn't happen normally)
        obs = self._encoder.encode(self._game_state, self.agent_players[0])
        return obs, {"legal_actions": [], "action_mask": np.zeros(NUM_ACTIONS, dtype=np.bool_)}

    def step(self, action: int) -> tuple[np.ndarray, float, bool, bool, dict]:
        assert self._turn_manager is not None
        assert self._current_agent_player is not None

        # Execute the agent's action
        self._current_decision = self._turn_manager.execute_action(
            self._current_agent_player, action
        )

        # Run until next agent turn or game end
        result = self._run_until_agent_turn()

        # Compute reward
        current_pid = self._current_agent_player if self._current_agent_player is not None else self.agent_players[0]
        reward = self._compute_reward(current_pid)

        if result is not None:
            obs, info = result
            terminated = False
            return obs, reward, terminated, False, info

        # Game over
        obs = self._encoder.encode(self._game_state, current_pid)
        terminated = True

        # Final rank reward
        rank_reward = self._compute_rank_reward(current_pid)
        reward += rank_reward

        info = {
            "legal_actions": [],
            "action_mask": np.zeros(NUM_ACTIONS, dtype=np.bool_),
            "final_scores": [p.score for p in self._game_state.players],
            "winners": self._game_state.winners,
            "win_type": self._game_state.win_type,
        }
        return obs, reward, terminated, False, info

    def _run_until_agent_turn(self) -> tuple[np.ndarray, dict] | None:
        max_steps = 10000
        steps = 0

        while steps < max_steps:
            steps += 1
            decision = self._current_decision

            if decision is None or decision.get("terminated", False) or decision.get("phase") == "game_over":
                self._current_agent_player = None
                return None

            active_player = decision.get("player")
            if active_player is None:
                self._current_agent_player = None
                return None

            # Check if active player is agent-controlled
            if active_player in self.agent_players:
                self._current_agent_player = active_player
                obs = self._encoder.encode(self._game_state, active_player)
                legal = decision.get("legal_actions", [])
                mask = np.zeros(NUM_ACTIONS, dtype=np.bool_)
                for a in legal:
                    if 0 <= a < NUM_ACTIONS:
                        mask[a] = True
                info = {
                    "legal_actions": legal,
                    "action_mask": mask,
                    "active_player": active_player,
                }
                return obs, info

            # Non-agent player: auto-resolve
            agent = self._agents.get(active_player)
            if agent is not None:
                legal = decision.get("legal_actions", [ACTION_PASS])
                obs_for_agent = self._encoder.encode(self._game_state, active_player)
                action = agent.choose_action(obs_for_agent, legal, self._game_state, active_player)
            else:
                action = ACTION_PASS

            self._current_decision = self._turn_manager.execute_action(active_player, action)

        # Safety: treat as game over
        self._current_agent_player = None
        return None

    def _compute_reward(self, player_id: int) -> float:
        current_score = self._game_state.players[player_id].score
        prev_score = self._prev_scores[player_id]
        self._prev_scores[player_id] = current_score
        return (current_score - prev_score) / STARTING_SCORE

    def _compute_rank_reward(self, player_id: int) -> float:
        scores = [(p.score, p.player_id) for p in self._game_state.players]
        scores.sort(reverse=True)
        for rank, (score, pid) in enumerate(scores):
            if pid == player_id:
                return [1.0, 0.5, 0.0, -0.5][rank]
        return 0.0

    # --- Multi-agent API ---

    def reset_multi(self, seed: int | None = None) -> dict[int, tuple[np.ndarray, dict]]:
        self.reset(seed=seed)
        results: dict[int, tuple[np.ndarray, dict]] = {}
        for pid in self.agent_players:
            obs = self._encoder.encode(self._game_state, pid)
            legal = self._current_decision.get("legal_actions", []) if self._current_decision else []
            mask = np.zeros(NUM_ACTIONS, dtype=np.bool_)
            for a in legal:
                if 0 <= a < NUM_ACTIONS:
                    mask[a] = True
            results[pid] = (obs, {"legal_actions": legal, "action_mask": mask})
        return results

    def step_multi(self, actions: dict[int, int]) -> dict[int, tuple[np.ndarray, float, bool, bool, dict]]:
        assert self._turn_manager is not None

        # Execute the action for the current active agent
        if self._current_agent_player is not None and self._current_agent_player in actions:
            self._current_decision = self._turn_manager.execute_action(
                self._current_agent_player, actions[self._current_agent_player]
            )

        # Run until next decision point
        result = self._run_until_agent_turn()

        results: dict[int, tuple[np.ndarray, float, bool, bool, dict]] = {}
        terminated = result is None

        for pid in self.agent_players:
            if result is not None and self._current_agent_player == pid:
                obs, info = result
                reward = self._compute_reward(pid)
                results[pid] = (obs, reward, False, False, info)
            elif terminated:
                obs = self._encoder.encode(self._game_state, pid)
                reward = self._compute_reward(pid) + self._compute_rank_reward(pid)
                results[pid] = (obs, reward, True, False, {
                    "legal_actions": [],
                    "action_mask": np.zeros(NUM_ACTIONS, dtype=np.bool_),
                })
            else:
                # Not this player's turn - return no-op
                obs = self._encoder.encode(self._game_state, pid)
                results[pid] = (obs, 0.0, False, False, {})

        return results

    def render(self) -> np.ndarray | None:
        if self.render_mode == "full":
            self._render_full()
        elif self.render_mode == "ansi" or self.render_mode == "human":
            self._render_text()
        elif self.render_mode in ("rgb_array", "pygame"):
            return self._render_pygame()
        return None

    def _render_full(self) -> None:
        import sys
        import io
        from riichi_mahjong.observation.renderer import render_game_state
        viewer = self.agent_players[0] if self.agent_players else 0
        text = render_game_state(self._game_state, viewer=viewer, show_all_hands=False)
        # Handle Windows terminal encoding
        try:
            print(text)
        except UnicodeEncodeError:
            sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
            print(text)

    def _render_pygame(self) -> np.ndarray:
        from riichi_mahjong.observation.pygame_renderer import PygameRenderer
        if self._pygame_renderer is None:
            self._pygame_renderer = PygameRenderer(
                viewer=self.viewer,
                show_all_hands=self.show_all_hands,
            )
        return self._pygame_renderer.render(self._game_state)

    def close(self) -> None:
        if self._pygame_renderer is not None:
            self._pygame_renderer.close()
            self._pygame_renderer = None

    def _render_text(self) -> None:
        gs = self._game_state
        round_names = {27: "东", 28: "南"}
        round_name = round_names.get(gs.round_wind, "?")
        print(f"\n===== {round_name}{gs.kyoku_number}局 {gs.honba}本场 =====")
        for p in gs.players:
            hand_str = " ".join(
                f"{t // 4}" for t in sorted(p.hand)
            )
            melds_str = f" melds={len(p.melds)}"
            riichi_str = " [立直]" if p.is_riichi else ""
            print(f"  Player {p.player_id}: score={p.score} hand={hand_str}{melds_str}{riichi_str}")
        if gs.last_discard is not None:
            print(f"  Last discard: {gs.last_discard} by Player {gs.last_discard_player}")
        print(f"  Wall remaining: {gs.wall.remaining}")
        print(f"  Turn: {gs.turn_number}")
