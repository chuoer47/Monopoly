from __future__ import annotations

from dataclasses import asdict
from typing import Any

from monopoly.strategy_api import ManagedStrategy, StrategyContext, StrategyDecision


SAFE_BUILTINS: dict[str, Any] = {
    "abs": abs,
    "all": all,
    "any": any,
    "bool": bool,
    "dict": dict,
    "enumerate": enumerate,
    "float": float,
    "int": int,
    "len": len,
    "list": list,
    "max": max,
    "min": min,
    "range": range,
    "round": round,
    "set": set,
    "sorted": sorted,
    "sum": sum,
    "tuple": tuple,
    "zip": zip,
}

ALLOWED_DECISION_KEYS = {
    "buy_property",
    "max_auction_bid",
    "build_budget",
    "pay_to_leave_jail",
    "use_jail_card",
    "unmortgage_budget",
}

DEFAULT_CUSTOM_SOURCE = """def decide(ctx):
    phase = ctx["phase"]
    cash = ctx["player"]["cash"]
    space = ctx["space"]

    if phase == "land" and space and space["price"]:
        should_buy = cash - space["price"] >= 250 and space["price"] <= 260
        return {"buy_property": should_buy}

    if phase == "auction" and space and space["price"]:
        max_bid = min(max(0, cash - 220), int(space["price"] * 0.95))
        return {"max_auction_bid": max_bid}

    if phase == "jail":
        return {
            "pay_to_leave_jail": cash >= 320 or ctx["player"]["jail_turns"] >= 2,
            "use_jail_card": ctx["player"]["get_out_of_jail_cards"] > 0,
        }

    if phase == "invest":
        return {"build_budget": max(0, cash - 300)}

    if phase == "unmortgage":
        return {"unmortgage_budget": max(0, cash - 260)}

    return {}
"""


def validate_custom_source(source: str, filename: str = "strategy.py") -> str | None:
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


def build_safe_context(ctx: StrategyContext) -> dict[str, Any]:
    player = ctx.player
    game = ctx.game
    players = []
    for item in game.state.players:
        players.append(
            {
                "player_id": item.player_id,
                "name": item.name,
                "cash": item.cash,
                "position": item.position,
                "bankrupt": item.bankrupt,
                "in_jail": item.in_jail,
                "jail_turns": item.jail_turns,
                "get_out_of_jail_cards": item.get_out_of_jail_cards,
                "strategy_key": item.strategy_key,
            }
        )

    board = []
    for space in game.state.board:
        board.append(
            {
                "index": space.index,
                "name": space.name,
                "kind": space.kind,
                "price": space.price,
                "mortgage_value": space.mortgage_value,
                "house_cost": space.house_cost,
                "color_group": space.color_group,
                "tax_amount": space.tax_amount,
                "owner_id": space.owner_id,
                "houses": space.houses,
                "mortgaged": space.mortgaged,
            }
        )

    safe_space = None
    if ctx.space is not None:
        safe_space = {
            "index": ctx.space.index,
            "name": ctx.space.name,
            "kind": ctx.space.kind,
            "price": ctx.space.price,
            "mortgage_value": ctx.space.mortgage_value,
            "house_cost": ctx.space.house_cost,
            "color_group": ctx.space.color_group,
            "tax_amount": ctx.space.tax_amount,
            "owner_id": ctx.space.owner_id,
            "houses": ctx.space.houses,
            "mortgaged": ctx.space.mortgaged,
        }

    return {
        "phase": ctx.phase,
        "player": {
            "player_id": player.player_id,
            "name": player.name,
            "cash": player.cash,
            "position": player.position,
            "bankrupt": player.bankrupt,
            "in_jail": player.in_jail,
            "jail_turns": player.jail_turns,
            "get_out_of_jail_cards": player.get_out_of_jail_cards,
            "last_roll": player.last_roll,
            "passed_go_count": player.passed_go_count,
        },
        "space": safe_space,
        "game": {
            "turn_number": game.state.turn_number,
            "current_player_id": game.current_player().player_id if not game.state.winner_id else None,
            "players": players,
            "board": board,
            "logs": list(game.state.logs),
            "last_turn": game.state.last_turn,
        },
    }


def _normalize_decision(result: Any) -> StrategyDecision:
    if result is None:
        return StrategyDecision()
    if isinstance(result, StrategyDecision):
        return result
    if isinstance(result, dict):
        filtered = {key: value for key, value in result.items() if key in ALLOWED_DECISION_KEYS}
        return StrategyDecision(**filtered)
    raise ValueError("策略函数必须返回 dict、StrategyDecision 或 None。")


def compile_custom_strategy(
    *,
    key: str,
    name: str,
    description: str,
    source: str,
) -> ManagedStrategy:
    error = validate_custom_source(source)
    if error:
        raise ValueError(error)

    global_ns: dict[str, Any] = {
        "__builtins__": SAFE_BUILTINS,
        "StrategyDecision": StrategyDecision,
    }
    local_ns: dict[str, Any] = {}
    exec(compile(source, key, "exec"), global_ns, local_ns)
    decide_func = local_ns.get("decide") or global_ns.get("decide")
    if not callable(decide_func):
        raise ValueError("自定义策略代码必须定义 decide(ctx) 函数。")

    def wrapped_decide(ctx: StrategyContext) -> StrategyDecision:
        safe_ctx = build_safe_context(ctx)
        try:
            result = decide_func(safe_ctx)
            return _normalize_decision(result)
        except Exception:
            return StrategyDecision()

    return ManagedStrategy(
        key=key,
        name=name,
        description=description,
        decide=wrapped_decide,
        is_custom=False,
    )
