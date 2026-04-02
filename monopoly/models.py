from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field


@dataclass
class Space:
    index: int
    name: str
    kind: str
    price: int = 0
    mortgage_value: int = 0
    house_cost: int = 0
    rents: tuple[int, ...] = ()
    color_group: str = ""
    description: str = ""
    tax_amount: int = 0
    owner_id: str | None = None
    houses: int = 0
    mortgaged: bool = False

    @property
    def is_purchasable(self) -> bool:
        return self.kind in {"property", "railroad", "utility"}


@dataclass
class Player:
    player_id: str
    name: str
    color: str
    token: str
    strategy_key: str
    cash: int = 1500
    position: int = 0
    bankrupt: bool = False
    in_jail: bool = False
    jail_turns: int = 0
    get_out_of_jail_cards: int = 0
    last_roll: tuple[int, int] | None = None
    passed_go_count: int = 0

    @property
    def active(self) -> bool:
        return not self.bankrupt


@dataclass
class Card:
    deck: str
    title: str
    action: str
    amount: int = 0
    target: int | None = None
    collect_go: bool = False


@dataclass
class GameState:
    board: list[Space]
    players: list[Player]
    chance_deck: deque[Card]
    chest_deck: deque[Card]
    random_seed: int
    current_player_index: int = 0
    turn_number: int = 0
    winner_id: str | None = None
    logs: deque[str] = field(default_factory=lambda: deque(maxlen=15))
    last_turn: dict = field(default_factory=dict)
