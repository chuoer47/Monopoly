from __future__ import annotations

import asyncio
import random
import uuid
from dataclasses import dataclass, field
from typing import Any

from fastapi import WebSocket

from monopoly.engine import GameEngine
from monopoly.strategy_api import get_strategy, has_strategy, register_strategy, unregister_strategy
from multiplayer.strategy_runtime import DEFAULT_CUSTOM_SOURCE, compile_custom_strategy, validate_custom_source


BUILTIN_MULTIPLAYER_KEYS = ["aggressive", "steady", "conservative"]


@dataclass(slots=True)
class RoomPlayer:
    player_id: str
    name: str
    ready: bool = False
    connected: bool = False
    strategy_mode: str = "builtin"
    builtin_strategy_key: str = "steady"
    custom_strategy_name: str = "我的自定义策略"
    custom_strategy_description: str = "网页编写的自定义托管策略。"
    custom_strategy_source: str = DEFAULT_CUSTOM_SOURCE
    strategy_error: str | None = None


@dataclass
class Room:
    room_code: str
    host_player_id: str
    players: list[RoomPlayer]
    status: str = "lobby"
    engine: GameEngine | None = None
    animation_step_ms: int = 170
    connections: dict[str, set[WebSocket]] = field(default_factory=dict)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    resume_event: asyncio.Event = field(default_factory=asyncio.Event)
    loop_task: asyncio.Task | None = None
    runtime_strategy_keys: set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        self.resume_event.set()


class RoomService:
    def __init__(self) -> None:
        self.rooms: dict[str, Room] = {}
        self._random = random.Random()

    def builtin_catalog(self) -> list[dict[str, str]]:
        rows = []
        for key in BUILTIN_MULTIPLAYER_KEYS:
            strategy = get_strategy(key)
            rows.append(
                {
                    "key": strategy.key,
                    "name": strategy.name,
                    "description": strategy.description,
                }
            )
        return rows

    async def create_room(self, player_name: str) -> dict[str, Any]:
        room_code = self._generate_room_code()
        player = RoomPlayer(
            player_id=self._new_player_id(),
            name=player_name.strip() or "玩家",
            builtin_strategy_key="aggressive",
        )
        room = Room(room_code=room_code, host_player_id=player.player_id, players=[player])
        self.rooms[room_code] = room
        return {
            "room_code": room_code,
            "player_id": player.player_id,
            "room": self.serialize_room(room),
        }

    async def join_room(self, room_code: str, player_name: str) -> dict[str, Any]:
        room = self._get_room(room_code)
        async with room.lock:
            if room.status != "lobby":
                raise ValueError("房间已经开局，暂不支持中途加入。")
            if len(room.players) >= 6:
                raise ValueError("房间人数已满。")
            player = RoomPlayer(player_id=self._new_player_id(), name=player_name.strip() or "玩家")
            room.players.append(player)
        await self.broadcast_room(room_code)
        return {
            "room_code": room_code,
            "player_id": player.player_id,
            "room": self.serialize_room(room),
        }

    async def reconnect_room(self, room_code: str, player_id: str) -> dict[str, Any]:
        room = self._get_room(room_code)
        self._get_player(room, player_id)
        return {
            "room_code": room_code,
            "player_id": player_id,
            "room": self.serialize_room(room),
        }

    async def set_player_strategy(
        self,
        room_code: str,
        player_id: str,
        *,
        strategy_mode: str,
        builtin_strategy_key: str | None = None,
        custom_strategy_name: str | None = None,
        custom_strategy_description: str | None = None,
        custom_strategy_source: str | None = None,
    ) -> dict[str, Any]:
        room = self._get_room(room_code)
        async with room.lock:
            if room.status != "lobby":
                raise ValueError("开局后不能再修改策略。")
            player = self._get_player(room, player_id)
            if strategy_mode == "builtin":
                if builtin_strategy_key not in BUILTIN_MULTIPLAYER_KEYS:
                    raise ValueError("未知的内置策略。")
                player.strategy_mode = "builtin"
                player.builtin_strategy_key = builtin_strategy_key or "steady"
                player.strategy_error = None
            elif strategy_mode == "custom":
                source = (custom_strategy_source or "").replace("\r\n", "\n")
                error = validate_custom_source(source)
                if error:
                    raise ValueError(error)
                player.strategy_mode = "custom"
                player.custom_strategy_name = (custom_strategy_name or "我的自定义策略").strip() or "我的自定义策略"
                player.custom_strategy_description = (
                    (custom_strategy_description or "网页编写的自定义托管策略。").strip() or "网页编写的自定义托管策略。"
                )
                player.custom_strategy_source = source
                player.strategy_error = None
            else:
                raise ValueError("未知的策略模式。")
        await self.broadcast_room(room_code)
        return self.serialize_room(room)

    async def set_player_ready(self, room_code: str, player_id: str, ready: bool) -> dict[str, Any]:
        room = self._get_room(room_code)
        async with room.lock:
            if room.status != "lobby":
                raise ValueError("开局后不能修改准备状态。")
            player = self._get_player(room, player_id)
            player.ready = ready
        await self.broadcast_room(room_code)
        return self.serialize_room(room)

    async def set_animation_speed(self, room_code: str, player_id: str, animation_step_ms: int) -> dict[str, Any]:
        room = self._get_room(room_code)
        async with room.lock:
            self._require_host(room, player_id)
            room.animation_step_ms = max(70, min(420, int(animation_step_ms)))
        await self.broadcast_room(room_code)
        return self.serialize_room(room)

    async def start_game(self, room_code: str, player_id: str) -> dict[str, Any]:
        room = self._get_room(room_code)
        async with room.lock:
            self._require_host(room, player_id)
            if room.status != "lobby":
                raise ValueError("房间已经开始。")
            if len(room.players) < 2:
                raise ValueError("至少需要 2 名玩家才能开始。")
            if not all(player.ready for player in room.players):
                raise ValueError("所有玩家准备后才能开始。")

            self._unregister_room_runtime_strategies(room)
            player_configs: list[dict[str, str]] = []
            for player in room.players:
                strategy_key = self._resolve_player_strategy(room, player)
                player_configs.append({"name": player.name, "strategy_key": strategy_key})

            room.engine = GameEngine(player_configs, seed=self._random.randint(1, 99999999))
            room.status = "running"
            room.resume_event.set()
            room.loop_task = asyncio.create_task(self._room_loop(room.room_code))

        await self.broadcast_room(room_code)
        return self.serialize_room(room)

    async def pause_game(self, room_code: str, player_id: str) -> dict[str, Any]:
        room = self._get_room(room_code)
        async with room.lock:
            self._require_host(room, player_id)
            if room.status != "running":
                raise ValueError("当前不是运行状态。")
            room.status = "paused"
            room.resume_event.clear()
        await self.broadcast_room(room_code)
        return self.serialize_room(room)

    async def resume_game(self, room_code: str, player_id: str) -> dict[str, Any]:
        room = self._get_room(room_code)
        async with room.lock:
            self._require_host(room, player_id)
            if room.status != "paused":
                raise ValueError("当前不是暂停状态。")
            room.status = "running"
            room.resume_event.set()
            if room.loop_task is None or room.loop_task.done():
                room.loop_task = asyncio.create_task(self._room_loop(room.room_code))
        await self.broadcast_room(room_code)
        return self.serialize_room(room)

    async def dissolve_room(self, room_code: str, player_id: str) -> dict[str, Any]:
        room = self._get_room(room_code)
        sockets: list[WebSocket] = []
        loop_task: asyncio.Task | None = None

        async with room.lock:
            self._require_host(room, player_id)
            room.status = "closed"
            room.resume_event.set()
            loop_task = room.loop_task
            room.loop_task = None
            for player in room.players:
                player.connected = False
            for items in room.connections.values():
                sockets.extend(items)
            room.connections.clear()
            self._unregister_room_runtime_strategies(room)
            self.rooms.pop(room.room_code, None)

        current_task = asyncio.current_task()
        if loop_task is not None and loop_task is not current_task and not loop_task.done():
            loop_task.cancel()
            try:
                await loop_task
            except asyncio.CancelledError:
                pass

        await self._close_room_connections(sockets, room.room_code, "房主已解散房间。")
        return {"room_code": room.room_code, "status": "closed"}

    async def connect(self, room_code: str, player_id: str, websocket: WebSocket) -> None:
        room = self._get_room(room_code)
        await websocket.accept()
        async with room.lock:
            player = self._get_player(room, player_id)
            player.connected = True
            room.connections.setdefault(player_id, set()).add(websocket)
            payload = self.serialize_room(room)
        await websocket.send_json({"type": "room_state", "room": payload})
        await self.broadcast_room(room_code)

    async def disconnect(self, room_code: str, player_id: str, websocket: WebSocket) -> None:
        room = self.rooms.get(room_code)
        if room is None:
            return
        async with room.lock:
            sockets = room.connections.get(player_id, set())
            sockets.discard(websocket)
            if not sockets:
                room.connections.pop(player_id, None)
                player = self._get_player(room, player_id)
                player.connected = False
        await self.broadcast_room(room_code)

    async def broadcast_room(self, room_code: str) -> None:
        room = self.rooms.get(room_code)
        if room is None:
            return
        payload = {"type": "room_state", "room": self.serialize_room(room)}
        sockets: list[tuple[str, WebSocket]] = []
        for player_id, items in room.connections.items():
            for websocket in items:
                sockets.append((player_id, websocket))
        stale: list[tuple[str, WebSocket]] = []
        for player_id, websocket in sockets:
            try:
                await websocket.send_json(payload)
            except Exception:
                stale.append((player_id, websocket))
        if stale:
            async with room.lock:
                for player_id, websocket in stale:
                    room.connections.get(player_id, set()).discard(websocket)
                    if not room.connections.get(player_id):
                        room.connections.pop(player_id, None)
                        self._get_player(room, player_id).connected = False

    def serialize_room(self, room: Room) -> dict[str, Any]:
        return {
            "room_code": room.room_code,
            "status": room.status,
            "host_player_id": room.host_player_id,
            "animation_step_ms": room.animation_step_ms,
            "builtin_strategies": self.builtin_catalog(),
            "players": [
                {
                    "player_id": player.player_id,
                    "name": player.name,
                    "ready": player.ready,
                    "connected": player.connected,
                    "strategy_mode": player.strategy_mode,
                    "builtin_strategy_key": player.builtin_strategy_key,
                    "custom_strategy_name": player.custom_strategy_name,
                    "custom_strategy_description": player.custom_strategy_description,
                    "custom_strategy_source": player.custom_strategy_source,
                    "strategy_error": player.strategy_error,
                }
                for player in room.players
            ],
            "game": room.engine.snapshot() if room.engine is not None else None,
        }

    async def _room_loop(self, room_code: str) -> None:
        room = self._get_room(room_code)
        try:
            while True:
                await room.resume_event.wait()
                async with room.lock:
                    if room.status != "running" or room.engine is None:
                        if room.status in {"finished", "lobby"}:
                            return
                        continue
                    room.engine.step()
                    if room.engine.state.winner_id:
                        room.status = "finished"
                    last_turn = room.engine.state.last_turn
                    delay_ms = self.compute_turn_delay_ms(last_turn, room.animation_step_ms)
                await self.broadcast_room(room_code)
                if room.status == "finished":
                    return
                remaining = delay_ms / 1000
                while remaining > 0:
                    await room.resume_event.wait()
                    slice_seconds = min(0.12, remaining)
                    await asyncio.sleep(slice_seconds)
                    remaining -= slice_seconds
        finally:
            room.loop_task = None

    def compute_turn_delay_ms(self, turn_data: dict | None, animation_step_ms: int) -> int:
        if not turn_data:
            return max(260, animation_step_ms * 2)
        path = turn_data.get("path") or []
        move_count = max(0, len(path) - 1)
        settle_ms = max(320, int(animation_step_ms * 1.9))
        if move_count == 0:
            return settle_ms
        return move_count * animation_step_ms + settle_ms

    def _resolve_player_strategy(self, room: Room, player: RoomPlayer) -> str:
        if player.strategy_mode == "builtin":
            return player.builtin_strategy_key
        strategy_key = f"room_{room.room_code}_{player.player_id}"
        if has_strategy(strategy_key):
            unregister_strategy(strategy_key)
        strategy = compile_custom_strategy(
            key=strategy_key,
            name=player.custom_strategy_name,
            description=player.custom_strategy_description,
            source=player.custom_strategy_source,
        )
        register_strategy(strategy)
        room.runtime_strategy_keys.add(strategy_key)
        return strategy_key

    def _unregister_room_runtime_strategies(self, room: Room) -> None:
        for key in list(room.runtime_strategy_keys):
            unregister_strategy(key)
        room.runtime_strategy_keys.clear()

    async def _close_room_connections(self, sockets: list[WebSocket], room_code: str, reason: str) -> None:
        payload = {
            "type": "room_closed",
            "room_code": room_code,
            "reason": reason,
        }
        for websocket in sockets:
            try:
                await websocket.send_json(payload)
            except Exception:
                pass
        for websocket in sockets:
            try:
                await websocket.close(code=4408, reason=reason)
            except Exception:
                pass

    def _generate_room_code(self) -> str:
        alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
        while True:
            room_code = "".join(self._random.choice(alphabet) for _ in range(6))
            if room_code not in self.rooms:
                return room_code

    def _new_player_id(self) -> str:
        return uuid.uuid4().hex

    def _get_room(self, room_code: str) -> Room:
        room = self.rooms.get(room_code.upper())
        if room is None:
            raise ValueError("房间不存在。")
        return room

    def _get_player(self, room: Room, player_id: str) -> RoomPlayer:
        for player in room.players:
            if player.player_id == player_id:
                return player
        raise ValueError("玩家不存在。")

    def _require_host(self, room: Room, player_id: str) -> None:
        if room.host_player_id != player_id:
            raise ValueError("只有房主可以执行这个操作。")
