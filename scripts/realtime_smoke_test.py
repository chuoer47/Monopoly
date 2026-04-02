from __future__ import annotations

import sys
import time
from pathlib import Path

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from realtime_server import app, rooms


def post(client: TestClient, path: str, payload: dict) -> dict:
    response = client.post(path, json=payload)
    if response.status_code != 200:
        raise SystemExit(f"{path} failed: {response.status_code} {response.text}")
    return response.json()


def receive_until_type(websocket, expected_type: str, max_messages: int = 12) -> dict:
    for _ in range(max_messages):
        payload = websocket.receive_json()
        if payload.get("type") == expected_type:
            return payload
    raise SystemExit(f"Realtime smoke test failed: websocket did not receive {expected_type}.")


def stop_room_loops() -> None:
    for room in rooms.rooms.values():
        room.status = "finished"
        room.resume_event.set()


def main() -> None:
    rooms.rooms.clear()

    with TestClient(app) as client:
        if client.get("/play").status_code != 200:
            raise SystemExit("Realtime smoke test failed: /play page is unavailable.")
        if client.post("/api/strategies/validate", json={"source": "def decide(ctx):\n    return {}\n"}).status_code != 200:
            raise SystemExit("Realtime smoke test failed: strategy validation endpoint is unavailable.")

        created = post(client, "/api/rooms/create", {"player_name": "Host"})
        room_code = created["room_code"]
        host_id = created["player_id"]

        with client.websocket_connect(f"/ws/rooms/{room_code}/{host_id}") as websocket:
            initial_state = websocket.receive_json()
            if initial_state.get("type") != "room_state":
                raise SystemExit("Realtime smoke test failed: websocket did not return room_state.")
            websocket.receive_json()

            joined = post(client, f"/api/rooms/{room_code}/join", {"player_name": "Player 2"})
            joined_state = websocket.receive_json()
            joined_ids = {player["player_id"] for player in joined_state["room"]["players"]}
            if joined["player_id"] not in joined_ids:
                raise SystemExit("Realtime smoke test failed: join broadcast was not delivered.")

            post(
                client,
                f"/api/rooms/{room_code}/strategy",
                {
                    "player_id": host_id,
                    "strategy_mode": "builtin",
                    "builtin_strategy_key": "aggressive",
                },
            )
            websocket.receive_json()

            post(
                client,
                f"/api/rooms/{room_code}/strategy",
                {
                    "player_id": joined["player_id"],
                    "strategy_mode": "custom",
                    "custom_strategy_name": "Campus Investor",
                    "custom_strategy_description": "Smoke test custom strategy",
                    "custom_strategy_source": (
                        "def decide(ctx):\n"
                        "    if ctx['phase'] == 'land' and ctx['space'] and ctx['space']['price']:\n"
                        "        reserve = 240\n"
                        "        return {'buy_property': ctx['player']['cash'] - ctx['space']['price'] >= reserve}\n"
                        "    if ctx['phase'] == 'auction' and ctx['space'] and ctx['space']['price']:\n"
                        "        max_bid = min(max(0, ctx['player']['cash'] - 220), ctx['space']['price'])\n"
                        "        return {'max_auction_bid': max_bid}\n"
                        "    if ctx['phase'] == 'invest':\n"
                        "        return {'build_budget': max(0, ctx['player']['cash'] - 280)}\n"
                        "    return {}\n"
                    ),
                },
            )
            websocket.receive_json()

            post(client, f"/api/rooms/{room_code}/animation", {"player_id": host_id, "animation_step_ms": 70})
            websocket.receive_json()

            post(client, f"/api/rooms/{room_code}/ready", {"player_id": host_id, "ready": True})
            websocket.receive_json()
            post(client, f"/api/rooms/{room_code}/ready", {"player_id": joined["player_id"], "ready": True})
            websocket.receive_json()

            post(client, f"/api/rooms/{room_code}/start", {"player_id": host_id})
            websocket.receive_json()

            time.sleep(1.1)
            running_state = post(
                client,
                f"/api/rooms/{room_code}/reconnect",
                {"player_id": host_id},
            )["room"]
            game = running_state["game"]
            if not game or game["turn_number"] < 1:
                raise SystemExit("Realtime smoke test failed: game did not advance after start.")

            first_turn_number = game["turn_number"]

            post(client, f"/api/rooms/{room_code}/pause", {"player_id": host_id})
            websocket.receive_json()
            time.sleep(0.5)
            paused_state = post(
                client,
                f"/api/rooms/{room_code}/reconnect",
                {"player_id": host_id},
            )["room"]
            paused_turn_number = paused_state["game"]["turn_number"]
            if paused_state["status"] != "paused":
                raise SystemExit("Realtime smoke test failed: room did not enter paused state.")
            if paused_turn_number != first_turn_number:
                raise SystemExit("Realtime smoke test failed: game advanced while paused.")

            post(client, f"/api/rooms/{room_code}/resume", {"player_id": host_id})
            websocket.receive_json()
            time.sleep(1.1)
            resumed_state = post(
                client,
                f"/api/rooms/{room_code}/reconnect",
                {"player_id": host_id},
            )["room"]
            resumed_turn_number = resumed_state["game"]["turn_number"]
            if resumed_state["status"] not in {"running", "finished"}:
                raise SystemExit("Realtime smoke test failed: room did not resume.")
            if resumed_turn_number < paused_turn_number:
                raise SystemExit("Realtime smoke test failed: turn number moved backwards.")

            dissolved = post(client, f"/api/rooms/{room_code}/dissolve", {"player_id": host_id})
            if dissolved["status"] != "closed":
                raise SystemExit("Realtime smoke test failed: room was not dissolved.")

            closed_message = receive_until_type(websocket, "room_closed")

            reconnect_response = client.post(
                f"/api/rooms/{room_code}/reconnect",
                json={"player_id": host_id},
            )
            if reconnect_response.status_code == 200:
                raise SystemExit("Realtime smoke test failed: dissolved room still accepts reconnect.")
            if room_code in rooms.rooms:
                raise SystemExit("Realtime smoke test failed: dissolved room still exists in memory.")

            print("Realtime room:", room_code)
            print("Status before dissolve:", resumed_state["status"])
            print("Turn number before dissolve:", resumed_turn_number)
            print("Players:", ", ".join(player["name"] for player in resumed_state["players"]))

    stop_room_loops()


if __name__ == "__main__":
    try:
        main()
    finally:
        stop_room_loops()
