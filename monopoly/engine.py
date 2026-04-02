from __future__ import annotations

import math
import random
from dataclasses import asdict

import monopoly.strategies  # noqa: F401
from monopoly.data import build_chance_deck, build_chest_deck, build_standard_board
from monopoly.models import Card, GameState, Player, Space
from monopoly.strategy_api import StrategyContext, get_strategy


TOKEN_POOL = ["A", "B", "C", "D", "E", "F"]
COLOR_POOL = ["#d74f45", "#3478f6", "#14a44d", "#d68b00", "#8b5cf6", "#e25c93"]
GO_SALARY = 200
JAIL_FINE = 50


class GameEngine:
    def __init__(self, player_configs: list[dict], seed: int) -> None:
        players = [
            Player(
                player_id=f"P{index + 1}",
                name=config.get("name", f"玩家 {index + 1}"),
                color=COLOR_POOL[index],
                token=TOKEN_POOL[index],
                strategy_key=config["strategy_key"],
            )
            for index, config in enumerate(player_configs)
        ]
        self.random = random.Random(seed)
        self.state = GameState(
            board=build_standard_board(),
            players=players,
            chance_deck=build_chance_deck(),
            chest_deck=build_chest_deck(),
            random_seed=seed,
        )
        self.random.shuffle(self.state.chance_deck)
        self.random.shuffle(self.state.chest_deck)
        self._log(f"新游戏开始，随机种子：{seed}")

    def current_player(self) -> Player:
        return self.state.players[self.state.current_player_index]

    def active_players(self) -> list[Player]:
        return [player for player in self.state.players if player.active]

    def player_properties(self, player: Player) -> list[Space]:
        return [space for space in self.state.board if space.owner_id == player.player_id]

    def calculate_net_worth(self, player: Player) -> int:
        total = player.cash
        for space in self.player_properties(player):
            total += space.mortgage_value if space.mortgaged else space.price + space.houses * space.house_cost
        return total

    def final_ranking(self) -> list[dict]:
        ranking = []
        for player in self.state.players:
            ranking.append(
                {
                    "玩家": player.name,
                    "策略": get_strategy(player.strategy_key).name,
                    "现金": player.cash,
                    "净资产": self.calculate_net_worth(player),
                    "状态": "破产" if player.bankrupt else "存活",
                    "地产数": len(self.player_properties(player)),
                }
            )
        ranking.sort(key=lambda item: item["净资产"], reverse=True)
        return ranking

    def snapshot(self) -> dict:
        players = []
        for player in self.state.players:
            item = asdict(player)
            item["net_worth"] = self.calculate_net_worth(player)
            players.append(item)
        return {
            "turn_number": self.state.turn_number,
            "winner_id": self.state.winner_id,
            "current_player_id": None if self.state.winner_id else self.current_player().player_id,
            "players": players,
            "board": [asdict(space) for space in self.state.board],
            "logs": list(self.state.logs),
            "last_turn": self.state.last_turn,
            "ranking": self.final_ranking(),
        }

    def step(self) -> dict:
        if self.state.winner_id:
            return self.state.last_turn

        player = self.current_player()
        while player.bankrupt:
            self._advance_turn()
            player = self.current_player()

        self.state.turn_number += 1
        start_position = player.position
        path = [player.position]
        events = [f"{player.name} 回合开始，现金 ¥{player.cash}"]
        dice_history: list[tuple[int, int]] = []

        if player.in_jail:
            turn_consumed = self._handle_jail_turn(player, path, events, dice_history)
            if turn_consumed:
                self._finalize_player_turn(player, events, start_position, path, dice_history)
                return self.state.last_turn

        doubled_chain = 0
        left_jail_by_doubles = False
        while True:
            die1, die2 = self._roll_dice()
            dice_history.append((die1, die2))
            player.last_roll = (die1, die2)
            steps = die1 + die2
            events.append(f"掷出 {die1} + {die2} = {steps}")

            if die1 == die2:
                doubled_chain += 1
                if doubled_chain == 3:
                    events.append("连续三次双骰，直接进监狱。")
                    self._send_to_jail(player, path)
                    break
            else:
                doubled_chain = 0

            self._move_steps(player, steps, path, collect_go=True)
            self._resolve_current_space(player, path, events, roll_total=steps)
            if player.bankrupt or self.state.winner_id or player.in_jail:
                break

            if left_jail_by_doubles:
                break

            if die1 == die2:
                events.append("双骰获得额外回合。")
                continue
            break

        if player.active and not player.in_jail:
            self._auto_unmortgage(player, events)
            self._auto_build(player, events)

        self._finalize_player_turn(player, events, start_position, path, dice_history)
        return self.state.last_turn

    def _roll_dice(self) -> tuple[int, int]:
        return self.random.randint(1, 6), self.random.randint(1, 6)

    def _move_steps(self, player: Player, steps: int, path: list[int], collect_go: bool) -> None:
        for _ in range(steps):
            player.position = (player.position + 1) % len(self.state.board)
            path.append(player.position)
            if collect_go and player.position == 0:
                player.cash += GO_SALARY
                player.passed_go_count += 1
                self._log(f"{player.name} 路过起点，领取 ¥{GO_SALARY}")

    def _move_to(self, player: Player, target: int, path: list[int], collect_go: bool) -> None:
        if collect_go and target < player.position:
            steps = len(self.state.board) - player.position + target
            self._move_steps(player, steps, path, collect_go=True)
            return
        while player.position != target:
            if target > player.position:
                player.position += 1
            else:
                player.position -= 1
            path.append(player.position)

    def _send_to_jail(self, player: Player, path: list[int]) -> None:
        player.position = 10
        player.in_jail = True
        player.jail_turns = 0
        path.append(10)
        self._log(f"{player.name} 被送入监狱。")

    def _resolve_current_space(self, player: Player, path: list[int], events: list[str], roll_total: int) -> None:
        space = self.state.board[player.position]
        if space.kind in {"property", "railroad", "utility"}:
            self._resolve_property_landing(player, space, events, roll_total)
            return
        if space.kind == "tax":
            events.append(f"停在 {space.name}，支付税费 ¥{space.tax_amount}")
            self._transfer_cash(player, None, space.tax_amount, events)
            return
        if space.kind == "chance":
            self._draw_card(player, path, events, "chance", roll_total)
            return
        if space.kind == "chest":
            self._draw_card(player, path, events, "chest", roll_total)
            return
        if space.kind == "go_to_jail":
            events.append("停在进入监狱，直接入狱。")
            self._send_to_jail(player, path)
            return
        if space.kind == "free":
            events.append("免费停车，没有事件发生。")
            return
        if space.kind == "jail":
            events.append("只是路过监狱。")
            return
        if space.kind == "go":
            events.append("停在起点。")

    def _resolve_property_landing(
        self, player: Player, space: Space, events: list[str], roll_total: int | None = None
    ) -> None:
        if space.owner_id is None:
            decision = get_strategy(player.strategy_key).decide(StrategyContext("land", player, self, space))
            if decision.buy_property and player.cash >= space.price:
                player.cash -= space.price
                space.owner_id = player.player_id
                events.append(f"买下 {space.name}，花费 ¥{space.price}")
                self._log(f"{player.name} 买下 {space.name}")
            else:
                events.append(f"放弃购买 {space.name}，进入拍卖。")
                self._run_auction(space, events)
            return

        if space.owner_id == player.player_id:
            events.append(f"回到自己的资产 {space.name}")
            return
        if space.mortgaged:
            events.append(f"{space.name} 已被抵押，无需支付租金。")
            return

        owner = self._player_by_id(space.owner_id)
        rent = self._calculate_rent(space, owner, roll_total or 0)
        events.append(f"停在 {owner.name} 的 {space.name}，支付租金 ¥{rent}")
        self._transfer_cash(player, owner, rent, events)

    def _run_auction(self, space: Space, events: list[str]) -> None:
        bids: list[tuple[int, Player]] = []
        for bidder in self.active_players():
            decision = get_strategy(bidder.strategy_key).decide(StrategyContext("auction", bidder, self, space))
            max_bid = min(bidder.cash, max(0, decision.max_auction_bid or 0))
            if max_bid >= 10:
                bids.append((max_bid, bidder))

        if not bids:
            events.append(f"{space.name} 无人竞拍，继续留在银行。")
            return

        bids.sort(key=lambda item: item[0], reverse=True)
        top_bid, winner = bids[0]
        second_bid = bids[1][0] if len(bids) > 1 else 0
        price = min(top_bid, max(10, second_bid + 10))
        winner.cash -= price
        space.owner_id = winner.player_id
        events.append(f"拍卖结果：{winner.name} 以 ¥{price} 拿下 {space.name}")
        self._log(f"{winner.name} 拍卖拿下 {space.name}")

    def _calculate_rent(self, space: Space, owner: Player, roll_total: int) -> int:
        if space.kind == "railroad":
            owned = len([item for item in self.player_properties(owner) if item.kind == "railroad"])
            return 25 * (2 ** max(0, owned - 1))
        if space.kind == "utility":
            owned = len([item for item in self.player_properties(owner) if item.kind == "utility"])
            return (10 if owned == 2 else 4) * max(1, roll_total)
        if space.houses > 0:
            return space.rents[space.houses]
        if self._owns_full_group(owner, space.color_group):
            return space.rents[0] * 2
        return space.rents[0]

    def _draw_card(
        self, player: Player, path: list[int], events: list[str], deck_name: str, roll_total: int
    ) -> None:
        deck = self.state.chance_deck if deck_name == "chance" else self.state.chest_deck
        card = deck.popleft()
        deck.append(card)
        events.append(f"抽到 {card.title}")
        self._apply_card(player, path, events, card, roll_total)

    def _apply_card(self, player: Player, path: list[int], events: list[str], card: Card, roll_total: int) -> None:
        if card.action == "collect":
            player.cash += card.amount
            events.append(f"获得 ¥{card.amount}")
            return
        if card.action == "pay":
            self._transfer_cash(player, None, card.amount, events)
            return
        if card.action == "move_to":
            self._move_to(player, card.target or 0, path, collect_go=card.collect_go)
            self._resolve_current_space(player, path, events, roll_total)
            return
        if card.action == "move_back":
            for _ in range(card.amount):
                player.position = (player.position - 1) % len(self.state.board)
                path.append(player.position)
            self._resolve_current_space(player, path, events, roll_total)
            return
        if card.action == "nearest_railroad":
            while True:
                player.position = (player.position + 1) % len(self.state.board)
                path.append(player.position)
                if player.position == 0:
                    player.cash += GO_SALARY
                    player.passed_go_count += 1
                if self.state.board[player.position].kind == "railroad":
                    break
            self._resolve_current_space(player, path, events, roll_total)
            return
        if card.action == "go_to_jail":
            self._send_to_jail(player, path)
            return
        if card.action == "jail_card":
            player.get_out_of_jail_cards += 1
            events.append("获得 1 张免狱卡。")
            return
        if card.action == "collect_from_each":
            received = 0
            for other in self.active_players():
                if other.player_id == player.player_id:
                    continue
                pay = min(card.amount, other.cash)
                other.cash -= pay
                received += pay
            player.cash += received
            events.append(f"从其他玩家处共获得 ¥{received}")
            return
        if card.action == "street_repair":
            total = 0
            for space in self.player_properties(player):
                if space.houses == 0:
                    continue
                total += card.amount * (4 if space.houses == 5 else space.houses)
            if total:
                events.append(f"因房屋维修支付 ¥{total}")
                self._transfer_cash(player, None, total, events)
            else:
                events.append("你没有房屋，无需支付维修费。")

    def _transfer_cash(self, payer: Player, recipient: Player | None, amount: int, events: list[str]) -> None:
        if amount <= 0 or payer.bankrupt:
            return
        if payer.cash < amount:
            self._raise_cash(payer, amount, recipient, events)
        if payer.bankrupt:
            return
        payer.cash -= amount
        if recipient is not None:
            recipient.cash += amount

    def _raise_cash(self, player: Player, target_amount: int, creditor: Player | None, events: list[str]) -> None:
        if player.cash >= target_amount:
            return
        while player.cash < target_amount:
            sold = self._sell_one_building(player)
            if not sold:
                break
            events.append(sold)
        while player.cash < target_amount:
            mortgaged = self._mortgage_one_property(player)
            if not mortgaged:
                break
            events.append(mortgaged)
        if player.cash < target_amount:
            self._bankrupt_player(player, creditor, events)

    def _sell_one_building(self, player: Player) -> str | None:
        candidates = [
            space
            for space in self.player_properties(player)
            if space.kind == "property" and space.houses > 0 and self._group_can_sell(space)
        ]
        if not candidates:
            return None
        candidates.sort(key=lambda item: (item.house_cost, item.houses), reverse=True)
        space = candidates[0]
        space.houses -= 1
        proceeds = space.house_cost // 2
        player.cash += proceeds
        return f"卖掉 {space.name} 的一层建筑，回笼 ¥{proceeds}"

    def _mortgage_one_property(self, player: Player) -> str | None:
        candidates = [
            space
            for space in self.player_properties(player)
            if not space.mortgaged and space.houses == 0 and self._group_has_no_buildings(space.color_group)
        ]
        if not candidates:
            return None
        candidates.sort(key=lambda item: (self._monopoly_priority(item), item.price))
        space = candidates[0]
        space.mortgaged = True
        player.cash += space.mortgage_value
        return f"抵押 {space.name}，获得 ¥{space.mortgage_value}"

    def _bankrupt_player(self, player: Player, creditor: Player | None, events: list[str]) -> None:
        if player.bankrupt:
            return
        player.bankrupt = True
        player.in_jail = False
        player.jail_turns = 0
        events.append(f"{player.name} 破产出局。")
        if creditor is not None:
            creditor.cash += player.cash
        for space in self.player_properties(player):
            space.houses = 0
            if creditor is None:
                space.owner_id = None
                space.mortgaged = False
            else:
                space.owner_id = creditor.player_id
                if space.mortgaged:
                    interest = math.ceil(space.mortgage_value * 0.1)
                    if creditor.cash >= interest:
                        creditor.cash -= interest
        player.cash = 0
        if len(self.active_players()) == 1:
            winner = self.active_players()[0]
            self.state.winner_id = winner.player_id
            events.append(f"游戏结束，{winner.name} 获胜。")
            self._log(f"游戏结束，{winner.name} 获胜。")

    def _handle_jail_turn(
        self, player: Player, path: list[int], events: list[str], dice_history: list[tuple[int, int]]
    ) -> bool:
        player.jail_turns += 1
        decision = get_strategy(player.strategy_key).decide(StrategyContext("jail", player, self))
        if decision.use_jail_card and player.get_out_of_jail_cards > 0:
            player.get_out_of_jail_cards -= 1
            player.in_jail = False
            player.jail_turns = 0
            events.append("使用免狱卡出狱。")
            return False
        if decision.pay_to_leave_jail and player.cash >= JAIL_FINE:
            player.cash -= JAIL_FINE
            player.in_jail = False
            player.jail_turns = 0
            events.append(f"支付保释金 ¥{JAIL_FINE} 出狱。")
            return False

        die1, die2 = self._roll_dice()
        dice_history.append((die1, die2))
        player.last_roll = (die1, die2)
        steps = die1 + die2
        events.append(f"在监狱中掷出 {die1} + {die2} = {steps}")
        if die1 == die2:
            player.in_jail = False
            player.jail_turns = 0
            events.append("双骰出狱，本回合按点数移动。")
            self._move_steps(player, steps, path, collect_go=True)
            self._resolve_current_space(player, path, events, roll_total=steps)
            return True
        if player.jail_turns >= 3 and player.cash >= JAIL_FINE:
            player.cash -= JAIL_FINE
            player.in_jail = False
            player.jail_turns = 0
            events.append(f"第三回合仍未双骰，强制支付 ¥{JAIL_FINE} 后移动。")
            self._move_steps(player, steps, path, collect_go=True)
            self._resolve_current_space(player, path, events, roll_total=steps)
            return True

        events.append("未能出狱，本回合结束。")
        return True

    def _auto_unmortgage(self, player: Player, events: list[str]) -> None:
        budget = get_strategy(player.strategy_key).decide(StrategyContext("unmortgage", player, self)).unmortgage_budget or 0
        if budget <= 0:
            return
        spent = 0
        candidates = [space for space in self.player_properties(player) if space.mortgaged]
        candidates.sort(key=lambda item: (self._monopoly_priority(item), item.price), reverse=True)
        for space in candidates:
            cost = math.ceil(space.mortgage_value * 1.1)
            if spent + cost > budget or player.cash < cost:
                continue
            space.mortgaged = False
            player.cash -= cost
            spent += cost
            events.append(f"解押 {space.name}，花费 ¥{cost}")

    def _auto_build(self, player: Player, events: list[str]) -> None:
        budget = get_strategy(player.strategy_key).decide(StrategyContext("invest", player, self)).build_budget or 0
        if budget <= 0:
            return
        spent = 0
        while spent < budget:
            built = False
            for group_name in self._buildable_groups(player):
                group = self._spaces_by_group(group_name)
                group.sort(key=lambda item: (item.houses, item.price))
                candidate = group[0]
                if candidate.houses >= 5 or not self._group_can_build(candidate):
                    continue
                cost = candidate.house_cost
                if spent + cost > budget or player.cash < cost:
                    continue
                candidate.houses += 1
                player.cash -= cost
                spent += cost
                label = "酒店" if candidate.houses == 5 else f"{candidate.houses} 房"
                events.append(f"在 {candidate.name} 投资 {label}，花费 ¥{cost}")
                built = True
                break
            if not built:
                break

    def _buildable_groups(self, player: Player) -> list[str]:
        groups = []
        for group_name in {space.color_group for space in self.player_properties(player) if space.color_group}:
            group = self._spaces_by_group(group_name)
            if self._owns_full_group(player, group_name) and not any(space.mortgaged for space in group):
                groups.append(group_name)
        return sorted(groups, key=self._group_score, reverse=True)

    def _group_score(self, group_name: str) -> int:
        return sum(space.price for space in self._spaces_by_group(group_name))

    def _group_can_build(self, candidate: Space) -> bool:
        group = self._spaces_by_group(candidate.color_group)
        return candidate.houses <= min(space.houses for space in group)

    def _group_can_sell(self, candidate: Space) -> bool:
        group = self._spaces_by_group(candidate.color_group)
        return candidate.houses == max(space.houses for space in group)

    def _group_has_no_buildings(self, group_name: str) -> bool:
        if not group_name:
            return True
        return all(space.houses == 0 for space in self._spaces_by_group(group_name))

    def _owns_full_group(self, player: Player, group_name: str) -> bool:
        if not group_name:
            return False
        return all(space.owner_id == player.player_id for space in self._spaces_by_group(group_name))

    def _spaces_by_group(self, group_name: str) -> list[Space]:
        return [space for space in self.state.board if space.color_group == group_name]

    def _monopoly_priority(self, space: Space) -> int:
        if not space.color_group or not space.owner_id:
            return 0
        owner = self._player_by_id(space.owner_id)
        return int(self._owns_full_group(owner, space.color_group))

    def _player_by_id(self, player_id: str) -> Player:
        for player in self.state.players:
            if player.player_id == player_id:
                return player
        raise KeyError(player_id)

    def _finalize_player_turn(
        self, player: Player, events: list[str], start_position: int, path: list[int], dice_history: list[tuple[int, int]]
    ) -> None:
        for line in events:
            self._log(line)
        self.state.last_turn = {
            "player_id": player.player_id,
            "player_name": player.name,
            "start_position": start_position,
            "end_position": player.position,
            "path": path,
            "dice_history": dice_history,
            "events": events,
        }
        self._advance_turn()

    def _advance_turn(self) -> None:
        if self.state.winner_id:
            return
        next_index = self.state.current_player_index
        for _ in range(len(self.state.players)):
            next_index = (next_index + 1) % len(self.state.players)
            if not self.state.players[next_index].bankrupt:
                self.state.current_player_index = next_index
                return

    def _log(self, message: str) -> None:
        self.state.logs.appendleft(f"T{self.state.turn_number:03d} | {message}")
