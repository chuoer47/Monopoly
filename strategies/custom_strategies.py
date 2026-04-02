from monopoly.strategy_api import ManagedStrategy, StrategyContext, StrategyDecision, register_strategy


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
