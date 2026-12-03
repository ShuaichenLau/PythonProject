import json

import unicodedata
from langchain_core.messages import AIMessage, ToolMessage


# ==================== 显示宽度工具（CJK 占 2 格）====================
def _cw(ch: str) -> int:
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def _w(s: str) -> int:
    return sum(_cw(c) for c in s)


def _wrap(text: str, width: int) -> list[str]:
    """按显示宽度折行，不截断；原文 \\n 保留"""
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


def _emit(label: str, text, indent: str = "    ", width: int = 110) -> None:
    """打印「label : 内容」，内容折行 + 悬挂缩进，不截断"""
    s = "" if text is None else str(text)
    prefix = f"{indent}{label} : "
    cont = " " * _w(prefix)
    avail = max(20, width - _w(prefix))

    first = True
    for raw_line in s.split("\n"):
        for ln in _wrap(raw_line, avail):
            print((prefix if first else cont) + ln)
            first = False
    if first:
        print(prefix)


def _um(m) -> dict:
    """安全取 usage_metadata —— 只有 AIMessage 才有"""
    return getattr(m, "usage_metadata", None) or {}


# ==================== ⭐ 修正 1：工具状态判断 ====================
ERROR_MARKERS = (
    "error:", "exception", "traceback", "failed", "invalid", "timeout",
    "错误", "失败", "异常", "不存在", "无法", "不支持", "超时",
    "请重试", "未找到", "拒绝", "权限不足",
)


def _tool_failed(tm: ToolMessage) -> bool:
    """优先官方 status，其次关键词兜底"""
    st = getattr(tm, "status", None)
    if st == "error":
        return True
    if st == "success":
        return False
    c = (tm.content if isinstance(tm.content, str) else str(tm.content or "")).lower()
    return any(m in c for m in ERROR_MARKERS)


# ==================== 主函数 ====================
def analyze_state(state: dict, show_reasoning: bool = True, width: int = 200):
    """把 agent 返回的 state 翻译成人类可读的报告（内容不截断）"""

    def line(ch="-", n=72):
        print(ch * n)

    # ---------- ① 骨架 ----------
    print("\n① 顶层结构")
    line()
    for k, v in state.items():
        kind = type(v).__name__
        extra = f"（{len(v)} 项）" if isinstance(v, (list, dict)) else ""
        print(f"   {k:24s} : {kind}{extra}")

    msgs = state.get("messages", [])

    # ---------- ② 消息流 ----------
    print(f"\n② 消息流（共 {len(msgs)} 条）")
    line()

    for i, m in enumerate(msgs, 1):
        role = m.__class__.__name__.replace("Message", "")
        content = m.content if isinstance(m.content, str) else str(m.content or "")

        print(f"\n[{i}] {role}")

        # 内容（完整，折行）
        if content.strip():
            _emit("content", content, width=width)

        # 工具调用（参数完整）
        for tc in getattr(m, "tool_calls", None) or []:
            args_str = json.dumps(tc.get("args") or {}, ensure_ascii=False, indent=None)
            _emit("🔧 调用", f"{tc['name']}({args_str})", width=width)
            _emit("   call_id", tc.get("id", "-"), width=width)

        # 工具返回（完整 + 准确状态）
        if getattr(m, "tool_call_id", None):
            failed = _tool_failed(m)
            mark = "❌ 失败" if failed else "✅ 成功"
            st = getattr(m, "status", None)
            st_txt = f"  [status={st}]" if st else ""
            _emit("↩ 结果", f"{mark}{st_txt}  ← {getattr(m, 'name', '-')}", width=width)
            _emit("   tool_call_id", m.tool_call_id, width=width)

        # 思考过程（完整）
        if show_reasoning:
            r = (getattr(m, "additional_kwargs", {}) or {}).get("reasoning_content")
            if r and r.strip():
                _emit("💭 思考", r.strip(), width=width)

        # token
        u = _um(m)
        if u:
            rt = (u.get("output_token_details") or {}).get("reasoning", 0)
            tail = f"（其中思考 {rt}）" if rt else ""
            print(f"    📊 token : in={u.get('input_tokens')} "
                  f"out={u.get('output_tokens')}{tail}")

    # ---------- ②.5 配对检查 ----------
    call_ids, result_ids = [], []
    for m in msgs:
        for tc in getattr(m, "tool_calls", None) or []:
            call_ids.append(tc.get("id"))
        if getattr(m, "tool_call_id", None):
            result_ids.append(m.tool_call_id)

    missing = [i for i in call_ids if i not in result_ids]
    orphan = [i for i in result_ids if i not in call_ids]

    print(f"\n   🔗 配对检查：调用 {len(call_ids)} 个 / 返回 {len(result_ids)} 条")
    if not missing and not orphan:
        print("      ✅ 全部配对成功")
    else:
        if missing:
            print(f"      ⚠️ 无返回的调用：{missing}")
        if orphan:
            print(f"      ⚠️ 无调用的返回：{orphan}")

    # ---------- ③ 成本 ----------
    print("\n③ 成本合计")
    line()

    # ⭐ 修正 3：模型调用 = 带 usage_metadata 的 AIMessage 条数
    model_calls = sum(1 for m in msgs if isinstance(m, AIMessage) and _um(m))
    tool_calls = len(call_ids)

    ti = sum(_um(m).get("input_tokens", 0) for m in msgs)
    to = sum(_um(m).get("output_tokens", 0) for m in msgs)
    tc = sum((_um(m).get("input_token_details") or {}).get("cache_read", 0) for m in msgs)
    rt = sum((_um(m).get("output_token_details") or {}).get("reasoning", 0) for m in msgs)

    print(f"   模型调用 : {model_calls} 次")
    print(f"   工具调用 : {tool_calls} 次")
    print(f"   输入     : {ti}（缓存命中 {tc}）")
    print(f"   输出     : {to}（其中思考 {rt}）")
    print(f"   合计     : {ti + to}")

    # ---------- ④ 最终结果 ----------
    print("\n④ 最终结果")
    line()

    sr = state.get("structured_response")
    if sr is not None:
        print(f"   structured_response : {type(sr).__name__}")
        data = sr.model_dump() if hasattr(sr, "model_dump") else sr
        if isinstance(data, (dict, list)):
            for ln in json.dumps(data, ensure_ascii=False, indent=2).splitlines():
                print(f"   {ln}")
        else:
            _emit("", str(data), indent="   ", width=width)
    else:
        # ⭐ 修正 2：不再截断，完整输出
        last_ai = next(
            (m for m in reversed(msgs)
             if isinstance(m, AIMessage)
             and not getattr(m, "tool_calls", None)
             and isinstance(m.content, str) and m.content.strip()),
            None,
        )
        print("   ⚠️ 无 structured_response（本次未使用 response_format）")
        if last_ai:
            print("   模型最终回答（完整）：")
            for ln in last_ai.content.strip().split("\n"):
                for seg in _wrap(ln, width - 6):
                    print(f"     {seg}")
        else:
            print("   且最后没有 AI 文字回答")

    line("=", 72)