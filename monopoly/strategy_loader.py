from __future__ import annotations

import importlib
import sys
from pathlib import Path

from monopoly.strategy_api import clear_custom_strategies


CUSTOM_STRATEGY_RELATIVE_PATH = Path("strategies") / "custom_strategies.py"
DEFAULT_CUSTOM_STRATEGY_SOURCE = """from monopoly.strategy_api import ManagedStrategy, StrategyContext, StrategyDecision, register_strategy


def sample_value_strategy(ctx: StrategyContext) -> StrategyDecision:
    player = ctx.player
    space = ctx.space
    if ctx.phase == "land" and space and space.price:
        should_buy = space.price <= 260 and player.cash - space.price >= 260
        return StrategyDecision(buy_property=should_buy)
    if ctx.phase == "auction" and space and space.price:
        cap = min(max(0, player.cash - 240), int(space.price * 0.95))
        return StrategyDecision(max_auction_bid=cap)
    if ctx.phase == "jail":
        return StrategyDecision(
            pay_to_leave_jail=player.cash >= 320 or player.jail_turns >= 2,
            use_jail_card=player.get_out_of_jail_cards > 0,
        )
    if ctx.phase == "invest":
        return StrategyDecision(build_budget=max(0, player.cash - 360))
    if ctx.phase == "unmortgage":
        return StrategyDecision(unmortgage_budget=max(0, player.cash - 300))
    return StrategyDecision()


register_strategy(
    ManagedStrategy(
        key="custom_value",
        name="4. 自定义示例",
        description="示例：偏价值投资，留更多现金缓冲。",
        decide=sample_value_strategy,
        is_custom=True,
    )
)
"""


def get_custom_strategy_path(project_root: Path) -> Path:
    return project_root / CUSTOM_STRATEGY_RELATIVE_PATH


def ensure_custom_strategy_file(project_root: Path) -> Path:
    path = get_custom_strategy_path(project_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(DEFAULT_CUSTOM_STRATEGY_SOURCE, encoding="utf-8")
    return path


def read_custom_strategy_source(project_root: Path) -> str:
    return ensure_custom_strategy_file(project_root).read_text(encoding="utf-8")


def validate_custom_strategy_source(source: str, filename: str = "custom_strategies.py") -> str | None:
    try:
        compile(source, filename, "exec")
    except SyntaxError as exc:
        location = f"第 {exc.lineno} 行"
        if exc.offset:
            location += f" 第 {exc.offset} 列"
        return f"{location}：{exc.msg}"
    except Exception as exc:  # pragma: no cover
        return str(exc)
    return None


def save_custom_strategy_source(project_root: Path, source: str) -> Path:
    path = ensure_custom_strategy_file(project_root)
    path.write_text(source, encoding="utf-8")
    return path


def load_custom_strategies(project_root: Path) -> str | None:
    clear_custom_strategies()
    module_name = "strategies.custom_strategies"
    ensure_custom_strategy_file(project_root)
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    try:
        if module_name in sys.modules:
            importlib.reload(sys.modules[module_name])
        else:
            importlib.import_module(module_name)
        return None
    except Exception as exc:  # pragma: no cover
        return str(exc)
