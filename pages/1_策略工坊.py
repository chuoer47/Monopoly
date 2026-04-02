from __future__ import annotations

from pathlib import Path

import streamlit as st

import monopoly.strategies  # noqa: F401
from monopoly.strategy_api import all_strategies
from monopoly.strategy_loader import (
    DEFAULT_CUSTOM_STRATEGY_SOURCE,
    get_custom_strategy_path,
    load_custom_strategies,
    read_custom_strategy_source,
    save_custom_strategy_source,
    validate_custom_strategy_source,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
EDITOR_KEY = "strategy_editor_source"


def inject_style() -> None:
    st.markdown(
        """
        <style>
          @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=IBM+Plex+Sans:wght@400;600&display=swap');
          .stApp {
            background:
              radial-gradient(circle at top right, rgba(214, 184, 121, 0.18), transparent 32%),
              radial-gradient(circle at bottom left, rgba(39, 73, 90, 0.10), transparent 38%),
              #f4eddf;
            color: #1f2f3b;
            font-family: 'IBM Plex Sans', sans-serif;
          }
          .block-container {
            max-width: 1180px;
            padding-top: 1.2rem;
            padding-bottom: 1.4rem;
          }
          h1, h2, h3 {
            font-family: 'Space Grotesk', sans-serif;
            letter-spacing: 0.02em;
          }
          .info-card {
            padding: 16px 18px;
            border-radius: 18px;
            background: rgba(255,255,255,0.72);
            border: 1px solid rgba(36, 55, 70, 0.12);
            box-shadow: 0 12px 32px rgba(41, 59, 72, 0.08);
          }
          textarea {
            font-family: Consolas, "SFMono-Regular", Menlo, monospace !important;
            font-size: 14px !important;
          }
        </style>
        """,
        unsafe_allow_html=True,
    )


def load_editor_state(force: bool = False) -> None:
    if force or EDITOR_KEY not in st.session_state:
        st.session_state[EDITOR_KEY] = read_custom_strategy_source(PROJECT_ROOT)


def render_active_custom_strategies() -> None:
    rows = [
        {
            "key": strategy.key,
            "name": strategy.name,
            "description": strategy.description,
        }
        for strategy in all_strategies()
        if strategy.is_custom
    ]
    st.subheader("当前已注册的自定义策略")
    if rows:
        st.table(rows)
    else:
        st.info("当前没有成功加载的自定义策略。")


def render_reference() -> None:
    with st.expander("编写参考", expanded=False):
        st.markdown(
            """
            约束：

            - 文件里至少要调用一次 `register_strategy(...)`
            - `key` 必须唯一，建议以 `custom_` 开头
            - `is_custom=True` 必须保留
            - `decide(ctx)` 需要返回 `StrategyDecision(...)`

            `ctx.phase` 常见值：

            - `land`：落地后决定是否购买
            - `auction`：给出最高拍卖出价
            - `jail`：监狱阶段决定是否交钱或用卡
            - `invest`：回合末建房预算
            - `unmortgage`：回合末解押预算
            """
        )
        st.code(
            """from monopoly.strategy_api import ManagedStrategy, StrategyContext, StrategyDecision, register_strategy


def my_strategy(ctx: StrategyContext) -> StrategyDecision:
    if ctx.phase == "land":
        return StrategyDecision(buy_property=True)
    if ctx.phase == "auction":
        return StrategyDecision(max_auction_bid=200)
    if ctx.phase == "jail":
        return StrategyDecision(pay_to_leave_jail=False, use_jail_card=True)
    if ctx.phase == "invest":
        return StrategyDecision(build_budget=300)
    if ctx.phase == "unmortgage":
        return StrategyDecision(unmortgage_budget=200)
    return StrategyDecision()


register_strategy(
    ManagedStrategy(
        key="custom_my_strategy",
        name="4. 我的策略",
        description="在网页策略工坊里编写。",
        decide=my_strategy,
        is_custom=True,
    )
)""",
            language="python",
        )


def main() -> None:
    st.set_page_config(page_title="策略工坊", page_icon="🧠", layout="wide")
    inject_style()
    load_error = load_custom_strategies(PROJECT_ROOT)
    load_editor_state()

    st.title("策略工坊")
    st.caption("直接在网页里编写、保存并热加载自定义策略。")

    path = get_custom_strategy_path(PROJECT_ROOT)
    st.markdown(
        f"""
        <div class="info-card">
          <div><strong>目标文件</strong>：{path}</div>
          <div style="margin-top:6px;">保存成功后，回到主页即可直接选择新策略。</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if load_error:
        st.error(f"当前文件加载失败：{load_error}")

    render_reference()

    control_a, control_b, control_c = st.columns([1, 1, 1.4])
    with control_a:
        if st.button("从文件重载", use_container_width=True):
            load_editor_state(force=True)
            st.rerun()
    with control_b:
        if st.button("恢复示例模板", use_container_width=True):
            st.session_state[EDITOR_KEY] = DEFAULT_CUSTOM_STRATEGY_SOURCE
    with control_c:
        if st.button("保存并热加载", use_container_width=True, type="primary"):
            source = st.session_state[EDITOR_KEY]
            validation_error = validate_custom_strategy_source(source, path.name)
            if validation_error:
                st.error(f"语法检查失败：{validation_error}")
            else:
                save_custom_strategy_source(PROJECT_ROOT, source)
                reload_error = load_custom_strategies(PROJECT_ROOT)
                if reload_error:
                    st.error(f"保存成功，但热加载失败：{reload_error}")
                else:
                    st.success("保存成功，新的自定义策略已经热加载。")
                    load_editor_state(force=True)

    st.text_area(
        "策略代码",
        key=EDITOR_KEY,
        height=720,
        help="这里编辑的就是 strategies/custom_strategies.py 的实际内容。",
    )

    render_active_custom_strategies()


if __name__ == "__main__":
    main()
