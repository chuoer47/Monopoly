from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from multiplayer.service import RoomService
from multiplayer.strategy_runtime import validate_custom_source


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "realtime_ui"

app = FastAPI(title="Monopoly Realtime", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

rooms = RoomService()


class NamePayload(BaseModel):
    player_name: str = Field(min_length=1, max_length=24)


class ReconnectPayload(BaseModel):
    player_id: str


class ReadyPayload(BaseModel):
    player_id: str
    ready: bool


class ControlPayload(BaseModel):
    player_id: str


class AnimationPayload(BaseModel):
    player_id: str
    animation_step_ms: int


class StrategyPayload(BaseModel):
    player_id: str
    strategy_mode: str
    builtin_strategy_key: str | None = None
    custom_strategy_name: str | None = None
    custom_strategy_description: str | None = None
    custom_strategy_source: str | None = None


class StrategyValidatePayload(BaseModel):
    source: str


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/play")
async def play() -> FileResponse:
    return FileResponse(STATIC_DIR / "game.html")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/strategies/validate")
async def validate_strategy(payload: StrategyValidatePayload) -> dict[str, bool]:
    error = validate_custom_source((payload.source or "").replace("\r\n", "\n"))
    if error:
        raise HTTPException(status_code=400, detail=error)
    return {"ok": True}


@app.post("/api/rooms/create")
async def create_room(payload: NamePayload) -> dict:
    return await rooms.create_room(payload.player_name)


@app.post("/api/rooms/{room_code}/join")
async def join_room(room_code: str, payload: NamePayload) -> dict:
    try:
        return await rooms.join_room(room_code, payload.player_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/rooms/{room_code}/reconnect")
async def reconnect_room(room_code: str, payload: ReconnectPayload) -> dict:
    try:
        return await rooms.reconnect_room(room_code, payload.player_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/rooms/{room_code}/strategy")
async def save_strategy(room_code: str, payload: StrategyPayload) -> dict:
    try:
        room = await rooms.set_player_strategy(
            room_code,
            payload.player_id,
            strategy_mode=payload.strategy_mode,
            builtin_strategy_key=payload.builtin_strategy_key,
            custom_strategy_name=payload.custom_strategy_name,
            custom_strategy_description=payload.custom_strategy_description,
            custom_strategy_source=payload.custom_strategy_source,
        )
        return {"room": room}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/rooms/{room_code}/ready")
async def set_ready(room_code: str, payload: ReadyPayload) -> dict:
    try:
        room = await rooms.set_player_ready(room_code, payload.player_id, payload.ready)
        return {"room": room}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/rooms/{room_code}/animation")
async def set_animation(room_code: str, payload: AnimationPayload) -> dict:
    try:
        room = await rooms.set_animation_speed(room_code, payload.player_id, payload.animation_step_ms)
        return {"room": room}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/rooms/{room_code}/start")
async def start_room(room_code: str, payload: ControlPayload) -> dict:
    try:
        room = await rooms.start_game(room_code, payload.player_id)
        return {"room": room}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/rooms/{room_code}/pause")
async def pause_room(room_code: str, payload: ControlPayload) -> dict:
    try:
        room = await rooms.pause_game(room_code, payload.player_id)
        return {"room": room}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/rooms/{room_code}/resume")
async def resume_room(room_code: str, payload: ControlPayload) -> dict:
    try:
        room = await rooms.resume_game(room_code, payload.player_id)
        return {"room": room}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/rooms/{room_code}/dissolve")
async def dissolve_room(room_code: str, payload: ControlPayload) -> dict:
    try:
        return await rooms.dissolve_room(room_code, payload.player_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.websocket("/ws/rooms/{room_code}/{player_id}")
async def room_ws(room_code: str, player_id: str, websocket: WebSocket) -> None:
    try:
        await rooms.connect(room_code, player_id, websocket)
    except ValueError as exc:
        await websocket.close(code=4404, reason=str(exc))
        return

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await rooms.disconnect(room_code, player_id, websocket)
