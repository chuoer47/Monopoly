from __future__ import annotations

from pathlib import Path

import streamlit as st
from streamlit_autorefresh import st_autorefresh

import monopoly.strategies  # noqa: F401
from monopoly.engine import GameEngine
from monopoly.strategy_api import all_strategies, get_strategy
from monopoly.strategy_loader import load_custom_strategies
from monopoly.ui import render_board


PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_STRATEGIES = ["aggressive", "steady", "steady", "conservative", "conservative", "conservative"]
DEFAULT_ANIMATION_MS = 170


def init_state() -> None:
    st.session_state.setdefault("engine", None)
    st.session_state.setdefault("tick_seen", -1)
    st.session_state.setdefault("printed_result", False)
    st.session_state.setdefault("paused", False)


def start_new_game(player_count: int, strategy_keys: list[str], seed: int) -> None:
    configs = [{"name": f"玩家 {index + 1}", "strategy_key": strategy_keys[index]} for index in range(player_count)]
    st.session_state.engine = GameEngine(configs, seed)
    st.session_state.tick_seen = -1
    st.session_state.printed_result = False
    st.session_state.paused = False


def inject_style() -> None:
    st.markdown(
        """
        <style>
          @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=IBM+Plex+Sans:wght@400;600&display=swap');
          .stApp {
            background:
              radial-gradient(circle at top right, rgba(214, 184, 121, 0.20), transparent 32%),
              radial-gradient(circle at bottom left, rgba(39, 73, 90, 0.14), transparent 36%),
              #f4eddf;
            color: #1f2f3b;
            font-family: 'IBM Plex Sans', sans-serif;
          }
          .block-container {
            max-width: 1280px;
            padding-top: 1.2rem;
            padding-bottom: 1.4rem;
          }
          h1, h2, h3 {
            font-family: 'Space Grotesk', sans-serif;
            letter-spacing: 0.02em;
          }
          .metric-card {
            padding: 14px 16px;
            border-radius: 18px;
            background: rgba(255,255,255,0.7);
            border: 1px solid rgba(36, 55, 70, 0.12);
            box-shadow: 0 12px 32px rgba(41, 59, 72, 0.08);
          }
          .status-card {
            padding: 14px 18px;
            border-radius: 18px;
            background: linear-gradient(145deg, rgba(38, 59, 72, 0.94), rgba(76, 96, 103, 0.92));
            color: #f6efe2;
            box-shadow: 0 18px 34px rgba(31, 46, 57, 0.16);
          }
        </style>
        """,
        unsafe_allow_html=True,
    )


def compute_turn_delay_ms(turn_data: dict | None, animation_step_ms: int) -> int:
    if not turn_data:
        return max(260, animation_step_ms * 2)
    path = turn_data.get("path") or []
    move_count = max(0, len(path) - 1)
    settle_ms = max(320, int(animation_step_ms * 1.9))
    if move_count == 0:
        return settle_ms
    return move_count * animation_step_ms + settle_ms


def advance_one_turn(animation_step_ms: int) -> None:
    engine = st.session_state.engine
    if engine is None or engine.state.winner_id:
        return
    engine.step()
    if engine.state.winner_id:
        st.session_state.printed_result = False


def maybe_advance_game(animation_step_ms: int) -> None:
    engine = st.session_state.engine
    if engine is None or engine.state.winner_id or st.session_state.paused:
        return
    wait_ms = compute_turn_delay_ms(engine.state.last_turn, animation_step_ms)
    tick = st_autorefresh(interval=wait_ms, key="monopoly-auto-refresh")
    if tick > st.session_state.tick_seen:
        st.session_state.tick_seen = tick
        advance_one_turn(animation_step_ms)


def render_player_cards(snapshot: dict) -> None:
    columns = st.columns(len(snapshot["players"]))
    ranking_by_name = {item["玩家"]: item for item in snapshot["ranking"]}
    for column, player in zip(columns, snapshot["players"]):
        ranking = ranking_by_name[player["name"]]
        strategy = get_strategy(player["strategy_key"])
        with column:
            st.markdown(
                f"""
                <div class="metric-card">
                  <div style="display:flex;justify-content:space-between;align-items:center;">
                    <strong>{player['name']}</strong>
                    <span style="width:14px;height:14px;border-radius:999px;background:{player['color']};display:inline-block;"></span>
                  </div>
                  <div style="margin-top:8px;font-size:0.92rem;">{strategy.name}</div>
                  <div style="margin-top:8px;">现金：¥{player['cash']}</div>
                  <div>净资产：¥{ranking['净资产']}</div>
                  <div>地产：{ranking['地产数']}</div>
                  <div>位置：{player['position']}</div>
                  <div>状态：{'破产' if player['bankrupt'] else ('监狱中' if player['in_jail'] else '正常')}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_event_log(snapshot: dict) -> None:
    last_turn = snapshot.get("last_turn") or {}
    st.subheader("本回合事件")
    if last_turn.get("events"):
        for line in last_turn["events"]:
            st.write(f"- {line}")
    else:
        st.write("等待开始。")

    st.subheader("最近日志")
    for line in snapshot["logs"][:15]:
        st.caption(line)


def render_ranking(snapshot: dict) -> None:
    st.subheader("资产排名")
    st.table(snapshot["ranking"])


def render_sidebar(strategies: list, load_error: str | None) -> int:
    with st.sidebar:
        st.header("开局配置")
        if load_error:
            st.error(f"自定义策略加载失败：{load_error}")

        player_count = st.slider("玩家数量", min_value=2, max_value=6, value=4)
        seed = st.number_input("随机种子", min_value=1, max_value=99999999, value=20260401, step=1)
        animation_step_ms = st.slider(
            "棋子配速（毫秒/格）",
            min_value=70,
            max_value=420,
            value=DEFAULT_ANIMATION_MS,
            step=10,
            help="数值越小，棋子走得越快；自动推进会在本回合动画结束后才继续。",
        )

        labels = [strategy.name for strategy in strategies]
        label_to_key = {strategy.name: strategy.key for strategy in strategies}
        selected_keys = []
        for index in range(player_count):
            default_key = DEFAULT_STRATEGIES[index]
            default_label = next((strategy.name for strategy in strategies if strategy.key == default_key), labels[0])
            chosen_label = st.selectbox(
                f"玩家 {index + 1} 策略编号",
                labels,
                index=labels.index(default_label),
            )
            selected_keys.append(label_to_key[chosen_label])

        if st.button("开始新游戏", use_container_width=True, type="primary"):
            start_new_game(player_count, selected_keys, int(seed))
            st.rerun()

        engine = st.session_state.engine
        game_ready = engine is not None
        game_over = bool(game_ready and engine.state.winner_id)

        if game_ready and st.button("重新开局", use_container_width=True):
            start_new_game(player_count, selected_keys, int(seed))
            st.rerun()

        control_left, control_right = st.columns(2)
        with control_left:
            if st.button("暂停", use_container_width=True, disabled=not game_ready or st.session_state.paused or game_over):
                st.session_state.paused = True
        with control_right:
            if st.button("继续", use_container_width=True, disabled=not game_ready or not st.session_state.paused or game_over):
                st.session_state.paused = False
                st.session_state.tick_seen = -1

        if st.button("单步推进", use_container_width=True, disabled=not game_ready or not st.session_state.paused or game_over):
            advance_one_turn(animation_step_ms)

        st.markdown("---")
        st.caption("网页写策略：打开侧边栏页面导航中的“策略工坊”。")
        st.markdown("**策略说明**")
        for strategy in strategies:
            st.write(f"{strategy.name}: {strategy.description}")

    return animation_step_ms


def main() -> None:
    st.set_page_config(page_title="托管式大富翁", page_icon="🎲", layout="wide")
    init_state()
    inject_style()

    load_error = load_custom_strategies(PROJECT_ROOT)
    strategies = all_strategies()
    animation_step_ms = render_sidebar(strategies, load_error)

    maybe_advance_game(animation_step_ms)

    st.title("托管式大富翁")
    st.caption("固定策略开局，全程自动运行、自动结算、自动推进。")

    engine = st.session_state.engine
    if engine is None:
        st.info("在左侧选择每位玩家的托管策略后开始游戏。")
        st.code("自定义策略文件：strategies/custom_strategies.py", language="text")
        return

    snapshot = engine.snapshot()
    current_name = next((p["name"] for p in snapshot["players"] if p["player_id"] == snapshot["current_player_id"]), "-")
    current_wait_ms = compute_turn_delay_ms(snapshot.get("last_turn"), animation_step_ms)
    run_state = "已暂停" if st.session_state.paused else ("已结束" if snapshot["winner_id"] else "自动托管中")

    left, right = st.columns([2.5, 1.1], gap="large")

    with left:
        st.markdown(
            f"""
            <div class="status-card">
              <div style="font-size:1.15rem;font-weight:700;">{run_state}</div>
              <div style="margin-top:8px;">总回合数：{snapshot['turn_number']}</div>
              <div>当前行动：{current_name}</div>
              <div>动画配速：{animation_step_ms} ms / 格</div>
              <div>下一次自动推进等待：{current_wait_ms} ms</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.html(render_board(snapshot, animation_step_ms))

    with right:
        render_event_log(snapshot)

    st.subheader("玩家资产")
    render_player_cards(snapshot)
    render_ranking(snapshot)

    if snapshot["winner_id"]:
        winner = next(player for player in snapshot["players"] if player["player_id"] == snapshot["winner_id"])
        net_worth = next(item["净资产"] for item in snapshot["ranking"] if item["玩家"] == winner["name"])
        st.success(f"冠军：{winner['name']} | 最终净资产 ¥{net_worth}")
        if not st.session_state.printed_result:
            print("=== 最终资产排名 ===")
            for item in snapshot["ranking"]:
                print(item)
            st.session_state.printed_result = True


if __name__ == "__main__":
    main()
