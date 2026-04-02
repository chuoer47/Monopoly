from __future__ import annotations

from monopoly.strategy_api import ManagedStrategy, StrategyContext, StrategyDecision, register_strategy


def _aggressive(ctx: StrategyContext) -> StrategyDecision:
    player = ctx.player
    space = ctx.space
    if ctx.phase == "land" and space and space.price:
        return StrategyDecision(buy_property=player.cash - space.price >= 120)
    if ctx.phase == "auction" and space and space.price:
        max_bid = min(max(0, player.cash - 100), int(space.price * 1.25))
        return StrategyDecision(max_auction_bid=max_bid)
    if ctx.phase == "jail":
        return StrategyDecision(
            pay_to_leave_jail=player.cash >= 220 or player.jail_turns >= 2,
            use_jail_card=player.get_out_of_jail_cards > 0,
        )
    if ctx.phase == "invest":
        return StrategyDecision(build_budget=max(0, player.cash - 120))
    if ctx.phase == "unmortgage":
        return StrategyDecision(unmortgage_budget=max(0, player.cash - 180))
    return StrategyDecision()


def _steady(ctx: StrategyContext) -> StrategyDecision:
    player = ctx.player
    space = ctx.space
    if ctx.phase == "land" and space and space.price:
        should_buy = space.price <= 220 and player.cash - space.price >= 220
        return StrategyDecision(buy_property=should_buy)
    if ctx.phase == "auction" and space and space.price:
        if space.price > 220:
            return StrategyDecision(max_auction_bid=0)
        max_bid = min(max(0, player.cash - 220), space.price)
        return StrategyDecision(max_auction_bid=max_bid)
    if ctx.phase == "jail":
        return StrategyDecision(
            pay_to_leave_jail=player.cash >= 360 or player.jail_turns >= 2,
            use_jail_card=player.get_out_of_jail_cards > 0 and player.jail_turns >= 1,
        )
    if ctx.phase == "invest":
        return StrategyDecision(build_budget=max(0, player.cash - 320))
    if ctx.phase == "unmortgage":
        return StrategyDecision(unmortgage_budget=max(0, player.cash - 320))
    return StrategyDecision()


def _conservative(ctx: StrategyContext) -> StrategyDecision:
    if ctx.phase == "land":
        return StrategyDecision(buy_property=False)
    if ctx.phase == "auction":
        return StrategyDecision(max_auction_bid=0)
    if ctx.phase == "jail":
        return StrategyDecision(pay_to_leave_jail=False, use_jail_card=False)
    if ctx.phase == "invest":
        return StrategyDecision(build_budget=0)
    if ctx.phase == "unmortgage":
        return StrategyDecision(unmortgage_budget=0)
    return StrategyDecision()


def register_builtin_strategies() -> None:
    register_strategy(
        ManagedStrategy(
            key="aggressive",
            name="1. 激进型",
            description="优先买地，积极拍卖，现金够就建房和解押。",
            decide=_aggressive,
        )
    )
    register_strategy(
        ManagedStrategy(
            key="steady",
            name="2. 稳健型",
            description="只买相对便宜地产，保留更多流动资金。",
            decide=_steady,
        )
    )
    register_strategy(
        ManagedStrategy(
            key="conservative",
            name="3. 保守型",
            description="只吃工资，不买地、不拍卖、不建房。",
            decide=_conservative,
        )
    )


register_builtin_strategies()
