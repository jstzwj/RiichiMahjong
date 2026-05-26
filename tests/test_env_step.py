import numpy as np
import pytest

from riichi_mahjong.envs.riichi_env import RiichiMahjongEnv
from riichi_mahjong.utils.constants import NUM_ACTIONS, ACTION_PASS


class TestEnvStep:
    def test_reset_returns_observation(self):
        env = RiichiMahjongEnv(episode_scope="kyoku")
        obs, info = env.reset(seed=42)
        assert obs.shape == env.observation_space.shape
        assert "legal_actions" in info
        assert "action_mask" in info

    def test_step_with_legal_action(self):
        env = RiichiMahjongEnv(episode_scope="kyoku")
        obs, info = env.reset(seed=42)
        legal = info["legal_actions"]
        assert len(legal) > 0
        action = legal[0]
        obs2, reward, terminated, truncated, info2 = env.step(action)
        assert obs2.shape == env.observation_space.shape

    def test_observation_bounds(self):
        env = RiichiMahjongEnv(episode_scope="kyoku")
        obs, _ = env.reset(seed=42)
        assert obs.min() >= 0.0
        assert obs.max() <= 1.0

    def test_full_kyoku_episode(self):
        env = RiichiMahjongEnv(episode_scope="kyoku")
        obs, info = env.reset(seed=42)
        done = False
        steps = 0
        max_steps = 500

        while not done and steps < max_steps:
            legal = info.get("legal_actions", [])
            if not legal:
                break
            action = legal[0]  # take first legal action
            obs, reward, terminated, truncated, info = env.step(action)
            done = terminated or truncated
            steps += 1

        assert steps > 0

    def test_multi_agent_reset(self):
        env = RiichiMahjongEnv(
            episode_scope="kyoku",
            agent_players=[0, 1, 2, 3],
        )
        results = env.reset_multi(seed=42)
        assert isinstance(results, dict)

    def test_env_with_random_agents(self):
        """Run a full game with 4 random agents to check no crashes."""
        env = RiichiMahjongEnv(
            episode_scope="kyoku",
            agent_players=[0],
        )
        obs, info = env.reset(seed=123)
        done = False
        steps = 0

        while not done and steps < 1000:
            legal = info.get("legal_actions", [])
            if not legal:
                break
            # Random legal action
            action = int(np.random.choice(legal))
            obs, reward, terminated, truncated, info = env.step(action)
            done = terminated or truncated
            steps += 1

        assert steps > 0
