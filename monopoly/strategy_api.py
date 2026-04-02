from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass(slots=True)
class StrategyDecision:
    buy_property: bool | None = None
    max_auction_bid: int | None = None
    build_budget: int | None = None
    pay_to_leave_jail: bool | None = None
    use_jail_card: bool | None = None
    unmortgage_budget: int | None = None


@dataclass(slots=True)
class StrategyContext:
    phase: str
    player: object
    game: object
    space: object | None = None


@dataclass(slots=True)
class ManagedStrategy:
    key: str
    name: str
    description: str
    decide: Callable[[StrategyContext], StrategyDecision]
    is_custom: bool = False


_REGISTRY: dict[str, ManagedStrategy] = {}
_CUSTOM_KEYS: set[str] = set()


def register_strategy(strategy: ManagedStrategy) -> None:
    _REGISTRY[strategy.key] = strategy
    if strategy.is_custom:
        _CUSTOM_KEYS.add(strategy.key)


def unregister_strategy(key: str) -> None:
    _REGISTRY.pop(key, None)
    _CUSTOM_KEYS.discard(key)


def clear_custom_strategies() -> None:
    for key in list(_CUSTOM_KEYS):
        _REGISTRY.pop(key, None)
    _CUSTOM_KEYS.clear()


def get_strategy(key: str) -> ManagedStrategy:
    return _REGISTRY[key]


def all_strategies() -> list[ManagedStrategy]:
    return list(_REGISTRY.values())


def has_strategy(key: str) -> bool:
    return key in _REGISTRY
