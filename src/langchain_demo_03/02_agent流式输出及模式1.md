# 这段代码展示的是「**节点级流式**」（默认 `updates` 模式），不是逐字流式

## 一、先看代码里没写的那个参数

```python
for chunk in agent.stream({...}):      # ⚠️ 没写 stream_mode
```

**`stream()` 不传 `stream_mode` 时，默认是 `"updates"`** —— 意思是：

> 每一个**节点执行完毕**，就把该节点的状态增量推给你一次。

所以你的输出是 **5 段**，不是几百个字。

---

## 二、把这 5 个 chunk 读懂

```
chunk 1  {'model': {'messages': [AIMessage(tool_calls=[3个])]}}
              ↑ 节点名        ↑ 状态键      ↑ 本轮的增量
```

| # | 节点 | 内容 | 意味着 |
|:-:|:---:|------|--------|
| 1 | `model` | `AIMessage(content="我来为您查询…", tool_calls=[3个])` | 模型决定**并行调 3 个工具** |
| 2 | `tools` | `ToolMessage(check_order_history)` | 一个工具完成 |
| 3 | `tools` | `ToolMessage(query_customer_data)` | 又一个工具完成 |
| 4 | `tools` | `ToolMessage(get_current_promotions)` | 第三个工具完成 |
| 5 | `model` | `AIMessage(最终回答，259 tokens)` | 模型汇总生成答案 |

```
┌─────────────────────────────────────────────────────────┐
│  ① START                                                │
│      ↓                                                  │
│  ② model 节点 ──► chunk 1（决定调 3 个工具）             │
│      ↓                                                  │
│  ③ tools 节点（3 个工具并行跑）                          │
│      ├─ check_order_history  ──► chunk 2                │
│      ├─ query_customer_data  ──► chunk 3   ← 谁先完成谁先推│
│      └─ get_current_promotions ─► chunk 4                │
│      ↓                                                  │
│  ④ model 节点 ──► chunk 5（最终回答）                    │
│      ↓                                                  │
│  ⑤ END                                                  │
└─────────────────────────────────────────────────────────┘
```

---

## 三、你问的"交叉能力"，关键证据在这里 👀

**看 `tools` 那 3 个 chunk 的顺序**：

| 实际推送顺序 | 工具名 | 它在 `tool_calls` 里的位置 |
|:---:|--------|:---:|
| chunk 2 | `check_order_history` | **第 2 个** ← 不是第一个 |
| chunk 3 | `query_customer_data` | **第 1 个** |
| chunk 4 | `get_current_promotions` | 第 3 个 |

**顺序和声明顺序不一致** → 说明这 3 个工具是**真正并行执行**的，**谁先跑完谁先推 chunk**。

模型的 reasoning 也明说了：

> *"These are independent, so I can call them all at once."*

所以"交叉能力"的准确理解是：

| 概念 | 是否体现 | 说明 |
|------|:---:|------|
| **并发（concurrent）** | ✅ 是 | 3 个工具同时跑，总耗时 ≈ 最慢那个 |
| **节点级推送（updates）** | ✅ 是 | 每个工具完成 → 各自推一次 chunk，看起来"交叉到达" |
| **逐 token 流式** | ❌ 不是 | 你这 5 个 chunk 里，最终回答是**一次性 259 token 全给你**，不是一点点蹦 |

---

## 四、流式其实有 3 个层次

```
第 1 层：节点级（updates）   ← 你现在这个
  {'model': {...}}
  {'tools': {...}}
  └─ 粒度：一个节点/一个工具完成一次

第 2 层：消息级（messages）  ← 逐 token，打字机效果
  (AIMessageChunk(content='已'), meta)
  (AIMessageChunk(content='为您'), meta)
  └─ 粒度：一个 token 一次

第 3 层：事件级（astream_events）
  on_chat_model_start / on_chat_model_stream / on_tool_start / on_tool_end ...
  └─ 粒度：框架内部每个动作都能看到（含工具开始时刻）
```

### 三种写法对照

```python
# ① 节点级（你现在的，默认）
for chunk in agent.stream(payload):                       # = stream_mode="updates"
    print(chunk)

# ② 逐 token（打字机效果）
for token, meta in agent.stream(payload, stream_mode="messages"):
    if isinstance(token.content, str) and token.content:
        print(token.content, end="", flush=True)

# ③ 同时要两种
for mode, chunk in agent.stream(payload, stream_mode=["updates", "messages"]):
    if mode == "updates":
        print(f"\n[节点] {list(chunk)}")
    elif mode == "messages":
        token, meta = chunk
        print(token.content or "", end="", flush=True)
```

---

## 五、如果想改造成"真正的流式体验"

把这段改成既有进度又有打字机效果：

```python
print(f"👤 用户：查询客户ID为cust123456的完整信息和可用优惠\n")
print("🤖 助手：", end="", flush=True)

for mode, chunk in agent.stream(
    {"messages": [{"role": "user", "content": "查询客户ID为cust123456的完整信息和可用优惠"}]},
    stream_mode=["updates", "messages"],
):
    # 节点进度（用不同颜色/图标区分）
    if mode == "updates":
        for node, update in chunk.items():
            for m in update.get("messages", []) or []:
                for tc in getattr(m, "tool_calls", None) or []:
                    print(f"\n  🔧 {tc['name']}({tc['args']})  ", end="")
                if getattr(m, "tool_call_id", None):
                    c = str(m.content)[:40].replace("\n", " ")
                    print(f"\n  ↩ {m.name}: {c}...  ", end="")

    # 逐 token 文本
    elif mode == "messages":
        token, meta = chunk
        if (meta or {}).get("langgraph_node") == "model":
            text = token.content
            if isinstance(text, str) and text:
                print(text, end="", flush=True)

print()
```

预期观感：

```
👤 用户：查询客户ID为cust123456的完整信息和可用优惠

🤖 助手：我来为您查询…
  🔧 query_customer_data({'customer_id': 'cust123456'})
  🔧 check_order_history({'customer_id': 'cust123456'})
  🔧 get_current_promotions({})
  ↩ check_order_history: {"total_orders": 15...
  ↩ query_customer_data: {"name": "张三"...
  ↩ get_current_promotions: {"promotions": ["老用户优惠"...
已为您查询完毕，客户 **cust123456** 的完整信息与可用优惠如下：    ← 这部分逐字蹦出来
```

> ⚠️ 记得 PyCharm 要勾 `Emulate terminal in output console`，否则逐字效果出不来。

---

## 六、`stream_mode` 四模式速查

| 模式 | yield 什么 | 观感 | 适合 |
|------|-----------|------|------|
| **`"updates"`**（默认） | `{节点名: {状态增量}}` | 跳着出 | 显示进度、调试 |
| `"values"` | 完整 state 快照 | 跳着出 | 拿最终结果 |
| **`"messages"`** | `(token_chunk, metadata)` | ⭐ 打字机 | 对话 UI |
| `"debug"` | 全部内部细节 | 极啰嗦 | 深度调试 |
| `["updates", "messages"]` | `(mode, chunk)` 元组 | 两者兼得 | ⭐ 生产推荐 |

---

## 七、这段代码还有 3 个小问题

| # | 问题 | 说明 |
|:-:|------|------|
| 1 | `print(chunk)` 原样打印整个对象 | 信息过载（chunk 1 那一行有 1500+ 字符）；应该像上面那样提取关键字段 |
| 2 | 没用 `flush=True` | 加上才能真正"实时"，否则被 stdout 缓冲攒着 |
| 3 | 工具返回 `Dict[str, Any]` | LangChain 会自动 `json.dumps` 成 ToolMessage，能跑；但更规范是自己 `json.dumps(..., ensure_ascii=False)`，可控缩进且中文不转义 |

> 顺带说一句：`query_customer_data` 的 docstring 里写"包含客户基本信息的字典"，但函数体**没有真正查库**，永远返回张三。这在练习里没问题，但要注意 —— 模型会把它当事实。

---

## 总结

| 问题 | 答案 |
|------|------|
| 这段想表达什么 | **`stream()` 默认走 `updates` 模式**，实现「节点级流式」：每个节点/工具执行完就推一次，用户不必等全部结束 |
| "交叉能力"指什么 | 严格说不是"交叉"，而是**并行工具各自完成、各自推送**的观感 —— 证据是 3 个 `tools` chunk 的顺序（check → query → promotions）和 `tool_calls` 声明顺序（query → check → promotions）**不一致** |
| 它是不是逐字流式 | ❌ 不是。最终回答是**一次性 259 token 全给**，没有打字机效果 |
| 想要逐字怎么办 | `stream_mode="messages"` + `print(token.content, end="", flush=True)` |
| 想两者都要 | `stream_mode=["updates", "messages"]`，循环里 `if mode == "updates" ... elif mode == "messages" ...` |
| 这段代码的亮点 | 模型自己判断"3 个查询互相独立 → 一次性并行调用"，省了一轮往返（reasoning 里写了 `"These are independent, so I can call them all at once."`） |

**一句话总结**：这段代码演示的是 **Agent 默认的 `updates` 流式模式** —— 每个节点跑完就推一次增量，所以你能依次看到「模型决定调 3 个工具 → 3 个工具各自返回（顺序和声明不同，证明是并行的）→ 模型汇总回答」；它不是逐字打字机效果，想要那个得把 `stream_mode` 改成 `"messages"`，想两者兼得就用 `stream_mode=["updates", "messages"]` 并在循环里按 `mode` 分支处理。


---
# `payload` 不是 LangChain 的关键字，是**我起的变量名** —— 指的就是传给 `stream()` 的那个输入字典

## 一、等价展开

```python
# 我简写的
for chunk in agent.stream(payload):
    ...

# 完整写法就是
for chunk in agent.stream({
    "messages": [
        {"role": "user", "content": "查询客户ID为cust123456的完整信息和可用优惠"}
    ]
}):
    ...
```

`payload` 只是把这坨 dict 提前存到变量里：

```python
payload = {
    "messages": [
        {"role": "user", "content": "查询客户ID为cust123456的完整信息和可用优惠"}
    ]
}

for chunk in agent.stream(payload):     # ← payload 就是这个 dict
    print(chunk)
```

---

## 二、它在 LangGraph 里的正式名字

```
payload  =  AgentState 的初始值（partial state）
         =  {"messages": [...]}  ← create_agent 必需的唯一键
```

```python
class AgentState(TypedDict):
    messages: Annotated[list, add_messages]   # ← 你传的就是这个
```

`stream()` / `invoke()` 接收的输入类型是 `dict`（状态字典），**不是** message list：

```python
agent.stream([HumanMessage("你好")])              # ❌ 报错
agent.stream({"messages": [HumanMessage("你好")]}) # ✅
```

---

## 三、`payload` 的 4 种常见形态

### ① 最常用：dict 形式的消息

```python
payload = {"messages": [{"role": "user", "content": "北京天气"}]}
```

### ② Message 对象形式（等价，更"LangChain 味"）

```python
from langchain_core.messages import HumanMessage

payload = {"messages": [HumanMessage(content="北京天气")]}
```

### ③ 多轮对话（带历史）

```python
payload = {
    "messages": [
        {"role": "user", "content": "北京天气"},
        {"role": "assistant", "content": "北京晴，25 度"},
        {"role": "user", "content": "那上海呢"},
    ]
}
```

### ④ 带 system prompt（通常用 `create_agent(system_prompt=...)` 更省事）

```python
payload = {
    "messages": [
        {"role": "system", "content": "你是旅行规划助手"},
        {"role": "user", "content": "北京天气"},
    ]
}
```

---

## 四、为什么建议用变量名

| 好处 | 说明 |
|------|------|
| **复用** | 同一份输入可以喂给 `invoke` / `stream` / `ainvoke` / `astream` |
| **可读** | 长 dict 塞在函数调用里会撑爆一行 |
| **好改** | 换问题只改一行，不用在嵌套括号里找 |
| **好打日志** | `print(payload)` 就能看到完整输入 |
| **好重放** | 存成 json 文件，下次直接读回来复现问题 |

```python
payload = {"messages": [{"role": "user", "content": "北京天气"}]}

# 同步一次
resp = agent.invoke(payload)

# 同步流式
for chunk in agent.stream(payload, stream_mode="updates"):
    ...

# 异步流式（注意：payload 可复用，但每次 stream 是独立一次执行）
async for chunk in agent.astream(payload, stream_mode="messages"):
    ...
```

> 社区教程里你可能见过 `inputs` / `input` / `state` / `input_state` —— **都是同一个东西**，纯命名习惯。

---

## 五、⚠️ 两个常见错误

### 错误 1：键名写成 `message`（少了 `s`）

```python
agent.stream({"message": [...]})        # ❌ KeyError: 'messages'
agent.stream({"messages": [...]})       # ✅
```

你最早那个文件里就有这一行被注释掉的错误写法：

```python
# resp: dict = agent.invoke({"message": [...]})     ← 错的
resp: dict = agent.invoke({"messages": [...]})      ← 对的
```

模型可能不报错但**看不到任何输入**（因为 state 里根本没有 `messages` 键），然后它会自己瞎编。

### 错误 2：直接传 list

```python
agent.stream([{"role": "user", "content": "你好"}])   # ❌
agent.stream({"messages": [{"role": "user", "content": "你好"}]})   # ✅
```

---

## 六、`batch` 的 payload 是**列表的列表**

```python
payloads = [
    {"messages": [{"role": "user", "content": "北京天气"}]},
    {"messages": [{"role": "user", "content": "上海天气"}]},
]

results = agent.batch(payloads)      # 每个 payload 一次独立执行
```

---

## 总结

| 问题 | 答案 |
|------|------|
| `payload` 是什么 | **不是 API 关键字**，是我起的变量名，指传给 `agent.stream()` 的输入 |
| 它的实际内容 | `{"messages": [{"role": "user", "content": "..."}]}` —— AgentState 的初始值 |
| LangGraph 里叫什么 | partial **state**（部分状态），`messages` 是唯一必需键 |
| 可以传 Message 对象吗 | ✅ `{"messages": [HumanMessage("...")]}` 等价 |
| 为什么用变量 | 复用给 invoke/stream/ainvoke、可读、好打日志、好重放 |
| 常见坑 | ① 键名写成 `message`（少 s）→ 模型收不到输入 ② 直接传 list → 报错 |
| batch 时 | `agent.batch([payload1, payload2])`，payload 是列表元素 |

**一句话总结**：`payload` 只是我给 `{"messages":[{"role":"user","content":"..."}]}` 这个**输入状态字典**起的变量名（社区里也叫 `inputs`/`state`），`agent.stream(payload)` 就是 `agent.stream({"messages": [...]})`；注意键名必须是 `messages`（带 s），而且必须是 dict 而不是 list。