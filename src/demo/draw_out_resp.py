import json

import unicodedata
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage


# ==================== 宽度工具 ====================
def _cw(ch: str) -> int:
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def _w(s: str) -> int:
    return sum(_cw(c) for c in s)


def _wrap(text: str, width: int) -> list[str]:
    if width <= 0:
        return [text]
    out, cur, w = [], [], 0
    for ch in text:
        if ch == "\n":
            out.append("".join(cur)); cur, w = [], 0
            continue
        cw = _cw(ch)
        if w + cw > width:
            out.append("".join(cur)); cur, w = [ch], cw
        else:
            cur.append(ch); w += cw
    out.append("".join(cur))
    return out or [""]


def _pad(s: str, n: int) -> str:
    gap = n - _w(s)
    return s + " " * gap if gap > 0 else s


OUT_W = 84
IN_W = OUT_W - 2


def _top(title: str) -> str:
    t = f" {title} "
    return "┌" + t + "─" * max(0, IN_W - _w(t)) + "┐"


def _row(text: str) -> str:
    return "│ " + _pad(text, IN_W - 2) + " │"


def _block(text: str, indent: str = "   ") -> list[str]:
    width = IN_W - 2 - _w(indent)
    return [_row(indent + ln) for ln in _wrap(text, width)]


def _bot(arrow: bool = True) -> str:
    if not arrow:
        return "└" + "─" * IN_W + "┘"
    pos = IN_W // 2
    return "└" + "─" * pos + "┬" + "─" * (IN_W - pos - 1) + "┘"


def _arrow(label: str = "") -> str:
    pos = IN_W // 2
    return " " * (pos + 1) + "▼" + ("  " + label if label else "")


# ==================== ⭐ 状态判断（核心修复）====================
ERROR_MARKERS = (
    "error:", "exception", "traceback", "failed", "invalid", "timeout",
    "错误", "失败", "异常", "不存在", "无法", "不支持", "超时",
    "请重试", "未找到", "拒绝", "权限不足",
)


def _tool_failed(tm: ToolMessage) -> bool:
    """工具返回是否代表失败：优先 status，其次关键词"""
    st = getattr(tm, "status", None)
    if st == "error":
        return True
    if st == "success":
        return False
    c = (tm.content if isinstance(tm.content, str) else str(tm.content or "")).lower()
    return any(m in c for m in ERROR_MARKERS)


# ==================== 主函数 ====================
def draw_flow(state: dict, show_reasoning: bool = True) -> None:
    msgs = state.get("messages", [])

    rounds, cur = [], None
    for m in msgs:
        if isinstance(m, AIMessage) and getattr(m, "tool_calls", None):
            cur = {"ai": m, "tools": []}
            rounds.append(cur)
        elif isinstance(m, ToolMessage) and cur is not None:
            cur["tools"].append(m)

    humans = [m for m in msgs if isinstance(m, HumanMessage)]      # ⭐ 全部 user
    ti = sum((getattr(m, "usage_metadata", None) or {}).get("input_tokens", 0) for m in msgs)
    to = sum((getattr(m, "usage_metadata", None) or {}).get("output_tokens", 0) for m in msgs)

    # 标题
    print()
    print("╔" + "═" * IN_W + "╗")
    head = f" 执行流程 · {len(rounds)} 轮 · {len(msgs)} 条消息 · {ti + to} tokens "
    print("║" + _pad(head.center(IN_W), IN_W) + "║")
    print("╚" + "═" * IN_W + "╝")

    # 用户输入（全部）
    if humans:
        print(f"\n  👤 用户输入（{len(humans)} 条）")
        for i, h in enumerate(humans, 1):
            txt = h.content if isinstance(h.content, str) else str(h.content)
            for j, ln in enumerate(_wrap(txt.strip(), IN_W - 10)):
                mark = f"[{i}] " if j == 0 else "    "
                print(f"     │ {mark}{ln}")
        print("     ▼")

    # 每一轮
    for n, r in enumerate(rounds, 1):
        ai = r["ai"]
        u = getattr(ai, "usage_metadata", None) or {}
        model = (getattr(ai, "response_metadata", {}) or {}).get("model_name", "?")
        rt = (u.get("output_token_details") or {}).get("reasoning", 0)
        is_last = (n == len(rounds))

        print("\n  " + _top(f"🔄 第 {n} 轮"))

        used = f"in={u.get('input_tokens')} out={u.get('output_tokens')}"
        if rt:
            used += f"  思考={rt}"
        for ln in _block(f"🤖 模型 {model}　{used}"):
            print("  " + ln)

        # 思考
        if show_reasoning:
            rc = ((getattr(ai, "additional_kwargs", {}) or {}).get("reasoning_content") or "").strip()
            if rc:
                print("  " + _row("💭 思考过程（reasoning_content）"))
                for ln in _block(rc, indent="      "):
                    print("  " + ln)

        # ⭐ 按 tool_call_id 配对：调用 + 返回紧挨着
        by_id = {tm.tool_call_id: tm for tm in r["tools"]}

        for tc in ai.tool_calls:
            print("  " + _row(f"🔧 调用工具 {tc['name']}"))
            args_str = json.dumps(tc.get("args") or {}, ensure_ascii=False)
            for ln in _block(f"参数：{args_str}", indent="      "):
                print("  " + ln)

            tm = by_id.get(tc.get("id"))
            if tm is None:
                print("  " + _row("      ⏳ 无对应返回（未执行 / 被中断）"))
                continue

            failed = _tool_failed(tm)
            mark = "❌" if failed else "✅"
            c = tm.content if isinstance(tm.content, str) else str(tm.content or "")
            for ln in _block(f"{mark} 返回：{c.strip()}", indent="      "):
                print("  " + ln)

            # 出错时把 status 也显示出来，方便确认
            if failed:
                st = getattr(tm, "status", None)
                if st:
                    print("  " + _row(f"      status = {st}"))

        print("  " + _bot(arrow=not is_last))
        if not is_last:
            print(_arrow("错误回传 → 模型重试"))

    # 模型最终回答
    last_ai = next(
        (m for m in reversed(msgs)
         if isinstance(m, AIMessage) and not getattr(m, "tool_calls", None)
         and isinstance(m.content, str) and m.content.strip()),
        None,
    )
    if last_ai:
        print("\n  💬 模型最终回答（完整）")
        for ln in _wrap(last_ai.content.strip(), IN_W - 6):
            print(f"     {ln}")

    # 结构化结果
    sr = state.get("structured_response")
    print()
    if sr is not None:
        print(f"  ✅ 最终结构化结果  {type(sr).__name__}")
        data = sr.model_dump() if hasattr(sr, "model_dump") else sr
        for ln in json.dumps(data, ensure_ascii=False, indent=2).splitlines():
            print(f"     {ln}")
    else:
        print("  ⚠️ 无 structured_response（本次未使用 response_format）")
        if last_ai:
            print("     如需结构化结果，请给 create_agent 加 response_format=你的Pydantic模型")

    print()