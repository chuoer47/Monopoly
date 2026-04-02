from __future__ import annotations

import html
from textwrap import dedent
from monopoly.data import COLOR_STYLES


BOARD_SIZE = 760
CELL = BOARD_SIZE // 11


def board_grid_position(index: int) -> tuple[int, int]:
    if index == 0:
        return 10, 10
    if 1 <= index <= 9:
        return 10, 10 - index
    if index == 10:
        return 10, 0
    if 11 <= index <= 19:
        return 10 - (index - 10), 0
    if index == 20:
        return 0, 0
    if 21 <= index <= 29:
        return 0, index - 20
    if index == 30:
        return 0, 10
    return index - 30, 10


def _token_position(index: int, slot: int) -> tuple[int, int]:
    row, col = board_grid_position(index)
    base_x = col * CELL + CELL // 2
    base_y = row * CELL + CELL // 2
    offsets = [(-16, -16), (12, -16), (-16, 12), (12, 12), (-2, -2), (26, 26)]
    dx, dy = offsets[slot % len(offsets)]
    return base_x + dx, base_y + dy


def render_board(snapshot: dict, animation_step_ms: int) -> str:
    board = snapshot["board"]
    players = snapshot["players"]
    last_turn = snapshot.get("last_turn") or {}
    moved_player_id = last_turn.get("player_id")
    moved_path = last_turn.get("path") or []
    final_positions = {player["player_id"]: player["position"] for player in players}

    occupancy: dict[int, list[str]] = {}
    for player in players:
        occupancy.setdefault(player["position"], []).append(player["player_id"])

    token_positions: dict[str, tuple[int, int]] = {}
    for board_index, player_ids in occupancy.items():
        for slot, player_id in enumerate(player_ids):
            token_positions[player_id] = _token_position(board_index, slot)

    moving_path: list[tuple[int, int]] = []
    if moved_player_id and moved_path:
        final_slot = occupancy.get(final_positions[moved_player_id], [moved_player_id]).index(moved_player_id)
        for step_index, board_index in enumerate(moved_path):
            slot = final_slot if step_index == len(moved_path) - 1 else 0
            moving_path.append(_token_position(board_index, slot))

    cells = []
    for space in board:
        row, col = board_grid_position(space["index"])
        accent = COLOR_STYLES.get(space["color_group"], "#6b7a90")
        owner = next((player for player in players if player["player_id"] == space["owner_id"]), None)
        detail = f"¥{space['price']}" if space["price"] else (f"¥{space['tax_amount']}" if space["tax_amount"] else "")
        building_text = "酒店" if space["houses"] == 5 else (f"{space['houses']} 房" if space["houses"] else "")
        cells.append(
            f"""
            <div class="cell kind-{space['kind']}" style="grid-row:{row + 1};grid-column:{col + 1};--accent:{accent};--owner:{owner['color'] if owner else 'transparent'};">
                <div class="accent"></div>
                <div class="cell-name">{html.escape(space['name'])}</div>
                <div class="cell-detail">{html.escape(detail)}</div>
                <div class="cell-owner">{html.escape(owner['name'] if owner else '银行')}</div>
                <div class="cell-build">{html.escape(building_text)}</div>
                {"<div class='mortgage'>抵押</div>" if space["mortgaged"] else ""}
            </div>
            """
        )

    tokens = []
    animated = len(moving_path) > 1
    keyframes = ""
    animation_duration = max(animation_step_ms * max(1, len(moving_path) - 1), animation_step_ms)
    if animated and moved_player_id:
        frames = []
        max_index = len(moving_path) - 1
        for index, (x, y) in enumerate(moving_path):
            percent = int((index / max_index) * 100) if max_index else 100
            frames.append(f"{percent}% {{ left:{x}px; top:{y}px; }}")
        keyframes = f"@keyframes tokenMove{moved_player_id} {{ {' '.join(frames)} }}"

    for player in players:
        x, y = token_positions[player["player_id"]]
        classes = "token"
        animation_style = ""
        if player["player_id"] == moved_player_id and animated:
            classes += " moving"
            x, y = moving_path[0]
            animation_style = f"animation: tokenMove{moved_player_id} {animation_duration}ms linear forwards;"
        tokens.append(
            f"""
            <div
                class="{classes}"
                style="left:{x}px;top:{y}px;background:{player['color']};opacity:{0.45 if player['bankrupt'] else 1};{animation_style}"
            >
                {html.escape('X' if player['bankrupt'] else player['token'])}
            </div>
            """
        )

    current_name = next((item["name"] for item in players if item["player_id"] == snapshot.get("current_player_id")), "-")
    title = "游戏结束" if snapshot.get("winner_id") else f"当前行动：{current_name}"

    return dedent(
        f"""
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=IBM+Plex+Sans:wght@400;600&display=swap');
      {keyframes}
      .board-wrap {{
        display:flex;
        justify-content:center;
        width:100%;
        margin-top:14px;
      }}
      .board {{
        width: {BOARD_SIZE}px;
        height: {BOARD_SIZE}px;
        position: relative;
        display: grid;
        grid-template-columns: repeat(11, 1fr);
        grid-template-rows: repeat(11, 1fr);
        background: radial-gradient(circle at 50% 50%, rgba(255,255,255,0.72), rgba(255,255,255,0.15)), #e8dcc1;
        border: 4px solid #243746;
        box-shadow: 0 22px 48px rgba(33, 45, 57, 0.18);
      }}
      .cell {{
        position: relative;
        overflow: hidden;
        border: 1px solid rgba(36, 55, 70, 0.28);
        background: linear-gradient(180deg, rgba(255,255,255,0.78), rgba(245,238,221,0.94));
        box-shadow: inset 0 0 0 3px var(--owner);
      }}
      .accent {{
        height: 8px;
        background: var(--accent);
      }}
      .cell-name {{
        font-size: 10px;
        font-weight: 700;
        padding: 6px 6px 0;
        line-height: 1.15;
        color: #1e2e3b;
      }}
      .cell-detail, .cell-owner, .cell-build, .mortgage {{
        padding: 0 6px;
        font-size: 9px;
        color: #425361;
        line-height: 1.2;
      }}
      .mortgage {{
        color: #a53a2e;
        font-weight: 700;
      }}
      .center-panel {{
        grid-row: 2 / 11;
        grid-column: 2 / 11;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        text-align: center;
        padding: 24px;
        background:
          linear-gradient(145deg, rgba(28,53,68,0.85), rgba(56,82,92,0.78)),
          radial-gradient(circle at top left, rgba(255,255,255,0.18), transparent 45%);
        color: #f8f2e6;
      }}
      .center-panel h2 {{
        margin: 0 0 12px;
        font-family: 'Space Grotesk', sans-serif;
        letter-spacing: 1px;
        font-size: 28px;
      }}
      .center-panel p {{
        margin: 4px 0;
        max-width: 380px;
        font-size: 14px;
        line-height: 1.5;
      }}
      .token {{
        position: absolute;
        width: 26px;
        height: 26px;
        border-radius: 999px;
        color: #fff;
        font-size: 11px;
        font-weight: 700;
        display: flex;
        align-items: center;
        justify-content: center;
        transform: translate(-50%, -50%);
        will-change: left, top;
        border: 2px solid rgba(255,255,255,0.92);
        box-shadow: 0 8px 16px rgba(21, 30, 38, 0.22);
      }}
      .legend {{
        margin-top: 16px;
        display: flex;
        gap: 16px;
        flex-wrap: wrap;
        justify-content: center;
      }}
      .legend-item {{
        display: flex;
        align-items: center;
        gap: 8px;
        font-size: 12px;
      }}
      .legend-dot {{
        width: 12px;
        height: 12px;
        border-radius: 999px;
      }}
    </style>
    <div class="board-wrap">
      <div class="board">
        {''.join(cells)}
        <div class="center-panel">
          <h2>MONOPOLY AUTO</h2>
          <p>{html.escape(title)}</p>
          <p>回合数：{snapshot['turn_number']}</p>
          <p>托管模式：开局选策略，后续按动画完成后自动推进。</p>
          <div class="legend">
            {''.join(
                f"<div class='legend-item'><span class='legend-dot' style='background:{player['color']}'></span>{html.escape(player['name'])}</div>"
                for player in players
            )}
          </div>
        </div>
        {''.join(tokens)}
      </div>
    </div>
    """
    ).strip()
