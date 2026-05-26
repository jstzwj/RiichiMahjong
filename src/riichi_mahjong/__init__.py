from riichi_mahjong.envs.riichi_env import RiichiMahjongEnv


def make(**kwargs) -> RiichiMahjongEnv:
    return RiichiMahjongEnv(**kwargs)


def play(
    episode_scope: str = "hanchan",
    viewer: int = 0,
    show_all_hands: bool = False,
    seed: int | None = None,
    step_delay: float = 0.5,
    agent_players: list[int] | None = None,
    gui: bool = False,
) -> None:
    """
    Run a full game with visualization in the terminal or pygame window.

    Args:
        episode_scope: "kyoku" for single hand, "hanchan" for full game.
        viewer: Which player's hand to show.
        show_all_hands: Show all hands (debug mode).
        seed: Random seed.
        step_delay: Seconds between steps.
        agent_players: Player IDs controlled by agents.
        gui: Use pygame GUI instead of terminal text.
    """
    import time
    import sys
    import io
    import numpy as np

    if agent_players is None:
        agent_players = [viewer]

    if gui:
        env = RiichiMahjongEnv(
            episode_scope=episode_scope,
            agent_players=agent_players,
            render_mode="pygame",
            viewer=viewer,
            show_all_hands=show_all_hands,
        )
    else:
        env = RiichiMahjongEnv(
            episode_scope=episode_scope,
            agent_players=agent_players,
        )

    # Fix Windows terminal encoding (for text mode)
    if not gui and sys.platform == "win32":
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

    from riichi_mahjong.agents.rule_based import RuleBasedAgent
    from riichi_mahjong.utils.constants import (
        ACTION_DISCARD_START, ACTION_TSUMO, ACTION_RON, ACTION_PASS,
    )

    obs, info = env.reset(seed=seed)
    done = False
    steps = 0

    if gui:
        # Pygame rendering
        from riichi_mahjong.observation.pygame_renderer import PygameRenderer
        renderer = PygameRenderer(viewer=viewer, show_all_hands=show_all_hands)

        # Initial render
        renderer.render(env._game_state)

        while not done and steps < 1000:
            for event in __import__("pygame").event.get():
                if event.type == __import__("pygame").QUIT:
                    renderer.close()
                    return

            legal = info.get("legal_actions", [])
            if not legal:
                break

            if env._current_agent_player is not None and env._current_agent_player in agent_players:
                agent = RuleBasedAgent()
                obs_for = env._encoder.encode(env._game_state, env._current_agent_player)
                action = agent.choose_action(obs_for, legal, env._game_state, env._current_agent_player)
            else:
                action = legal[0] if legal else ACTION_PASS

            obs, reward, terminated, truncated, info = env.step(action)
            done = terminated or truncated
            steps += 1

            renderer.render(env._game_state)

            if done and renderer.should_quit():
                break
            if step_delay > 0:
                time.sleep(step_delay)

        # Wait for user to close
        if not done or not renderer.should_quit():
            while not renderer.should_quit():
                time.sleep(0.1)
        renderer.close()
    else:
        # Terminal text rendering
        from riichi_mahjong.observation.renderer import render_game_state, render_compact

        print("\033[2J\033[H")
        print(render_game_state(env._game_state, viewer=viewer, show_all_hands=show_all_hands))
        print(f"\n  Step {steps}")
        if step_delay > 0:
            time.sleep(step_delay)

        while not done and steps < 1000:
            legal = info.get("legal_actions", [])
            if not legal:
                break

            if env._current_agent_player is not None and env._current_agent_player in agent_players:
                agent = RuleBasedAgent()
                obs_for = env._encoder.encode(env._game_state, env._current_agent_player)
                action = agent.choose_action(obs_for, legal, env._game_state, env._current_agent_player)
            else:
                action = legal[0] if legal else ACTION_PASS

            obs, reward, terminated, truncated, info = env.step(action)
            done = terminated or truncated
            steps += 1

            print("\033[2J\033[H")
            print(render_game_state(env._game_state, viewer=viewer, show_all_hands=show_all_hands))

            if env._current_agent_player is not None:
                print(f"\n  Step {steps} | Reward: {reward:+.4f}")

            if done:
                print(f"\n  {chr(0x1b)}[1m=== 对局结束 ==={chr(0x1b)}[0m")
                scores = [(p.score, p.player_id) for p in env._game_state.players]
                scores.sort(reverse=True)
                for rank, (score, pid) in enumerate(scores):
                    medal = ["①", "②", "③", "④"][rank]
                    print(f"  {medal} P{pid}: {score:,}")

            if step_delay > 0:
                time.sleep(step_delay)
