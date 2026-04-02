from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from monopoly.engine import GameEngine


def main() -> None:
    engine = GameEngine(
        [
            {"name": "玩家 1", "strategy_key": "aggressive"},
            {"name": "玩家 2", "strategy_key": "aggressive"},
            {"name": "玩家 3", "strategy_key": "steady"},
            {"name": "玩家 4", "strategy_key": "steady"},
        ],
        seed=20260401,
    )

    max_turns = 3000
    while not engine.state.winner_id and engine.state.turn_number < max_turns:
        engine.step()

    if not engine.state.winner_id:
        raise SystemExit(f"Smoke test failed: no winner after {max_turns} turns.")

    print("Smoke test winner:", engine.state.winner_id)
    for row in engine.final_ranking():
        print(row)


if __name__ == "__main__":
    main()
