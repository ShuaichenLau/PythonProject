# 这 4 张表是 **LangGraph checkpoint（断点/记忆）机制**自动建的

## 一、先明白它们在干什么

```
你调 agent.invoke(payload, config={"configurable": {"thread_id": "u001"}})
                        ↓
        每跑一个"超级步"，LangGraph 就把当前状态快照存进 MySQL
                        ↓
            下次同一个 thread_id 再 invoke，就能"接着上次"继续
```

```
                 ┌─────────────────────┐
   thread_id ───▶│     checkpoints     │  每一步的状态快照（链式）
                 │  主键:thread_id      │
                 │      +checkpoint_ns  │
                 │      +checkpoint_id  │
                 └──────────┬──────────┘
                            │ 每个快照有若干 channel 版本
                            ▼
                 ┌─────────────────────┐
                 │  checkpoint_blobs   │  各 channel 的**实际数据**（messages 等）
                 │ 主键:+channel        │
                 │      +version        │
                 └─────────────────────┘
                            │
                            ▼
                 ┌─────────────────────┐
                 │  checkpoint_writes  │  某任务的中间写入（pending writes）
                 │ 主键:+task_id +idx   │
                 └─────────────────────┘

                 ┌─────────────────────┐
                 │checkpoint_migrations│  schema 版本号，setup() 用，1 行
                 └─────────────────────┘
```

> ⚠️ 字段类型（`LONGTEXT` / `LONGBLOB` / `JSON`）随 `langgraph-checkpoint-mysql` 版本不同。想看真实结构先跑：
> ```sql
> SHOW CREATE TABLE checkpoints\G
> ```

---

## 二、逐表 + 逐字段

### 表 1：`checkpoints` —— 状态快照（主干）

| 字段 | 含义 | 排查价值 |
|------|------|:---:|
| `thread_id` | **会话ID**，你 `config["configurable"]["thread_id"]` 传的 | ⭐⭐⭐ |
| `checkpoint_ns` | 命名空间，主图为 `''`；**子图**是 `model:<uuid>` 这种 | ⭐⭐ |
| `checkpoint_id` | 该快照唯一ID（uuid，**时间有序**） | ⭐⭐⭐ |
| `parent_checkpoint_id` | 上一个快照ID → **形成链**；第一条为 `NULL` | ⭐⭐⭐ |
| `type` | 序列化类型，通常 `msgpack` | ⭐ |
| `checkpoint` | 序列化后的**完整状态**（JSON 外壳 + base64 msgpack 数据） | ⭐⭐⭐ |
| `metadata` | 元信息：`source` / `step` / `writes` / `parents` ← **这列是纯 JSON，SQL 能直接读！** | ⭐⭐⭐ |

`metadata` 里可读的字段示例：

```json
{
  "source": "loop",
  "step": 3,
  "writes": {"model": {"messages": [...]}},
  "parents": {}
}
```

### 表 2：`checkpoint_blobs` —— 各通道的实际数据

| 字段 | 含义 | 排查价值 |
|------|------|:---:|
| `thread_id` / `checkpoint_ns` | 同表1 | — |
| `channel` | **通道名**，如 `messages`、`branch:to:model`、`__start__` | ⭐⭐⭐ |
| `version` | 版本号（对应 checkpoint 里 `channel_versions` 的值） | ⭐⭐ |
| `type` | 序列化类型 | ⭐ |
| `blob` | **真正的数据**（msgpack 序列化，含所有消息） | ⭐⭐⭐ |

**这张表最占空间** —— `messages` 通道会把整个对话历史序列化存进去。

### 表 3：`checkpoint_writes` —— 中间写入 / 待处理写入

| 字段 | 含义 | 排查价值 |
|------|------|:---:|
| `thread_id` / `checkpoint_ns` / `checkpoint_id` | 归属哪个快照 | — |
| `task_id` | 超级步内任务ID（`model` 节点一次执行 = 一个 task） | ⭐⭐ |
| `idx` | 同一任务内多次写入的序号（并行工具各占一个 idx） | ⭐⭐⭐ |
| `channel` | 写入的目标通道 | ⭐⭐ |
| `type` | 序列化类型 | ⭐ |
| `blob` | 写入的内容 | ⭐⭐ |
| `task_path` | 任务路径（子图场景用） | ⭐ |

**并行工具调用**时这里会一个 task 对应多条 `idx` 记录 —— 是你排查"哪个工具没执行"的关键。

### 表 4：`checkpoint_migrations` —— 别管它

| 字段 | 含义 |
|------|------|
| `v` | 已应用的迁移版本号（通常只有 1 行，值 1、2、3…） |

`checkpointer.setup()` 靠它判断要不要建表/升级。**只有 setup 报错时才需要看它**。

---

## 三、⭐ 排查线索速查（SQL）

### ① 我有哪些会话？各有多少快照？

```sql
SELECT thread_id,
       COUNT(*)                        AS checkpoints,
       MIN(checkpoint_id)              AS first_cp,
       MAX(checkpoint_id)              AS last_cp
FROM checkpoints
GROUP BY thread_id
ORDER BY last_cp DESC;
```

### ② 某个会话的完整轨迹（**最有用的一条**）

```sql
SELECT checkpoint_id,
       parent_checkpoint_id,
       JSON_UNQUOTE(JSON_EXTRACT(metadata, '$.step'))   AS step,
       JSON_UNQUOTE(JSON_EXTRACT(metadata, '$.source')) AS source,
       LENGTH(checkpoint)                               AS cp_bytes,
       -- 从 checkpoint 里数一下有多少 channel
       JSON_LENGTH(JSON_EXTRACT(checkpoint, '$.channel_values')) AS n_channels
FROM checkpoints
WHERE thread_id = 'u001'
ORDER BY checkpoint_id;          -- checkpoint_id 是时间有序的 uuid
```

输出你能直接看到"**走了几步、每步干了什么、状态多大**"。

### ③ 某个会话都写了哪些通道

```sql
SELECT channel,
       COUNT(DISTINCT version) AS versions,
       SUM(LENGTH(blob))       AS total_bytes
FROM checkpoint_blobs
WHERE thread_id = 'u001'
GROUP BY channel
ORDER BY total_bytes DESC;
```

典型输出会让你看到 `messages` 一家独大。

### ④ 某一步的中间写入（并行任务在这里）

```sql
SELECT task_id, idx, channel, LENGTH(blob) AS bytes
FROM checkpoint_writes
WHERE thread_id = 'u001'
  AND checkpoint_id = '<上面查到的 checkpoint_id>'
ORDER BY task_id, idx;
```

**`idx` 有 0/1/2/3 四条 → 说明这一步并行跑了 4 个工具。**

### ⑤ 哪张表在吃磁盘

```sql
SELECT TABLE_NAME,
       TABLE_ROWS,
       ROUND(DATA_LENGTH / 1024 / 1024, 2)  AS data_mb,
       ROUND(INDEX_LENGTH / 1024 / 1024, 2) AS index_mb
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = 'langchain_db'
ORDER BY DATA_LENGTH DESC;
```

### ⑥ 是否出现子图（`checkpoint_ns` 非空）

```sql
SELECT thread_id, checkpoint_ns, COUNT(*) AS n
FROM checkpoints
WHERE checkpoint_ns <> ''
GROUP BY thread_id, checkpoint_ns;
```

> 你 `create_agent` 内部就是个子图，所以**很可能全是 `''`**；用了 `subgraph` / `create_agent` 嵌套时才会有值。

---

## 四、⚠️ 核心坑：**SQL 读不出对话内容**

```sql
SELECT checkpoint FROM checkpoints WHERE thread_id='u001' LIMIT 1;
```

你会看到类似：

```json
{
  "v": 1,
  "id": "1ef7e2a0-...",
  "ts": "2026-12-03T20:10:03+08:00",
  "channel_values": {
    "messages": "gASV...",          ← ⚠️ base64 编码的 msgpack
    "branch:to:model": null
  },
  "channel_versions": {"messages": "00000000000000000005.0.1234", ...},
  "versions_seen": {...}
}
```

| 列 | SQL 能否读懂 |
|----|:---:|
| `metadata`（step / source / writes） | ✅ **纯 JSON，能读** |
| `checkpoint` 里的 `v`/`id`/`ts`/`channel_versions` | ✅ 能读 |
| `checkpoint.channel_values.*` | ❌ **base64 msgpack** |
| `checkpoint_blobs.blob` | ❌ **msgpack 二进制** |
| `checkpoint_writes.blob` | ❌ 同上 |

### 想看对话内容 → 必须用 Python

```python
from langgraph.checkpoint.mysql.pymysql import PyMySQLSaver

DB_URI = "mysql+pymysql://root:admin@127.0.0.1:33306/langchain_db?charset=utf8mb4"
config = {"configurable": {"thread_id": "u001"}}

with PyMySQLSaver.from_conn_string(DB_URI) as cp:
    # ① 最新快照
    tup = cp.get_tuple(config)
    print("checkpoint_id:", tup.checkpoint["id"])
    print("step         :", tup.metadata.get("step"))
    for m in tup.checkpoint["channel_values"]["messages"]:
        print(f"  {type(m).__name__}: {str(m.content)[:60]}")

    # ② 历史轨迹（最近 10 个快照）
    print("\n=== 历史 ===")
    for t in cp.list(config, limit=10):
        msgs = t.checkpoint.get("channel_values", {}).get("messages", [])
        print(f"{t.checkpoint['id'][:8]}  step={t.metadata.get('step')}  "
              f"messages={len(msgs)}  parent={t.parent_config}")
```

**或者更简单 —— 直接问 agent：**

```python
state = agent.get_state(config)          # 拿最新状态
print(state.values["messages"])

history = list(agent.get_state_history(config))
for s in history:
    print(s.metadata.get("step"), len(s.values.get("messages", [])))
```

---

## 五、场景 → 查哪里（对照表）

| 症状 | 先查 | 关键 SQL / 代码 |
|------|------|----------------|
| **多轮对话"失忆"** | ① `thread_id` 是否一致 ② `SELECT COUNT(*) FROM checkpoints WHERE thread_id='xxx'` | 数量为 0 = 没传对 thread_id 或没配 checkpointer |
| **每次都是新对话** | `checkpoints` 里是否有该 thread | 检查 `config={"configurable":{"thread_id":...}}` 是否每轮都传了**同一个** |
| **状态"倒退"/重复执行** | `checkpoints` 的 `parent_checkpoint_id` 链 | 链断了说明中间被清理过 |
| **怀疑某个工具没执行** | `checkpoint_writes` 的 `task_id` + `idx` | 看 idx 0..N 是否齐全 |
| **表越来越大 / 磁盘吃紧** | `checkpoint_blobs` 的 `SUM(LENGTH(blob))` | 按 thread_id 清理旧会话 |
| **`setup()` 报错** | `checkpoint_migrations` | `SELECT * FROM checkpoint_migrations` 看版本号 |
| **反序列化报错** | `checkpoint.type` + `lc_versions` | msgpack/ormsgpack 版本不一致 → 统一环境 |
| **想知道模型原始思维链** | **不在这些表里** | `reasoning_content` 存在 `messages` 的 `additional_kwargs`，仍需 Python 读 |

---

## 六、清理与维护

### 删掉一个会话（顺序：writes → blobs → checkpoints）

```sql
DELETE FROM checkpoint_writes WHERE thread_id = 'test_thread';
DELETE FROM checkpoint_blobs  WHERE thread_id = 'test_thread';
DELETE FROM checkpoints       WHERE thread_id = 'test_thread';
```

> 没有外键约束，但**顺序别反**，否则中间失败会留下孤儿数据。

### 只保留最近 N 个快照（每个 thread）

```sql
-- 先看清要删哪些
SELECT checkpoint_id FROM checkpoints
WHERE thread_id = 'u001'
ORDER BY checkpoint_id DESC
LIMIT 100 OFFSET 20;      -- 第 21 个之后的全删
```

```sql
DELETE FROM checkpoints
WHERE thread_id = 'u001'
  AND checkpoint_id NOT IN (
    SELECT checkpoint_id FROM (
      SELECT checkpoint_id FROM checkpoints
      WHERE thread_id = 'u001'
      ORDER BY checkpoint_id DESC LIMIT 20
    ) AS keep
  );
```

⚠️ 删完 `checkpoints` 后，`checkpoint_blobs` / `checkpoint_writes` 里未被引用的行**不会自动清理**（是"垃圾但无害"）。想清干净就按 `thread_id` 整体删。

### 生产建议

| 措施 | 说明 |
|------|------|
| **定期按 thread_id 归档** | 老会话导出到冷表/对象存储 |
| **给 `checkpoints(thread_id, checkpoint_id)` 建索引** | 主键已覆盖 `(thread_id, checkpoint_ns, checkpoint_id)`，够用 |
| **监控 `checkpoint_blobs` 体积** | 长对话 + 大工具返回会让它暴涨 |
| **别用 `MEDIUMTEXT` 装不下就换 `LONGBLOB`** | 大 `messages` 可能超 16MB |

> 你贴的表状态里 `checkpoint_blobs`：`Data_length=49152`（48KB）`Rows=10` —— 现在很小，10 条 blob 平均 4.8KB/条，很正常。

---

## 七、4 个必知坑

| # | 坑 | 说明 |
|:-:|----|------|
| 1 | **`thread_id` 忘了传** | `config` 里没有 `configurable.thread_id` → 每次都是新会话，表里也不会累积 |
| 2 | **`from_conn_string` 是上下文管理器** | `with` 退出即关闭连接；想长期用要自己管连接，或每次 with |
| 3 | **`checkpoint` 里读不出对话** | `channel_values` 是 base64 msgpack，必须 Python 反序列化 |
| 4 | **`checkpoint_ns` 通常为 `''`** | 只有子图/嵌套 agent 才非空；查"为什么有重复数据"时先看它 |

---

## 总结

| 表 | 一句话作用 | 排查价值 |
|---|-----------|:---:|
| `checkpoints` | **每一步的状态快照**，靠 `parent_checkpoint_id` 串成链 | ⭐⭐⭐ 看"走了几步" |
| `checkpoint_blobs` | 各 channel 的**实际数据**（messages 都在这） | ⭐⭐⭐ 看"哪步数据多大" |
| `checkpoint_writes` | 任务的**中间写入**（并行工具各一条） | ⭐⭐ 看"工具都跑了吗" |
| `checkpoint_migrations` | schema 版本号 | ⭐ 只在 setup 报错时看 |

**排查三步法**：

```
① SELECT thread_id, COUNT(*) FROM checkpoints GROUP BY thread_id;
   → 确认会话存在、有多少步（不存在 → thread_id 传错）

② SELECT checkpoint_id, metadata->>'$.step', metadata->>'$.source'
   FROM checkpoints WHERE thread_id='xxx' ORDER BY checkpoint_id;
   → 看清执行轨迹（metadata 是纯 JSON，SQL 直接可读）

③ 想看对话内容 → 必须 Python：
   agent.get_state(config).values["messages"]
   或 PyMySQLSaver.get_tuple(config).checkpoint["channel_values"]["messages"]
   → 因为 channel_values / blob 是 base64 msgpack，SQL 永远读不出人类可读文本
```

**一句话总结**：这 4 张表是 LangGraph 的"存档系统" —— `checkpoints` 存每一步快照（靠 `parent_checkpoint_id` 成链）、`checkpoint_blobs` 存各通道真实数据（**messages 全在这里，且是 msgpack 二进制**）、`checkpoint_writes` 存任务中间写入（并行工具时一个 task 多条 `idx`）、`checkpoint_migrations` 只记 schema 版本；**排查时 SQL 只能读 `metadata` 列的结构信息（step/source/writes），想看对话内容必须用 Python 的 `agent.get_state(config)` 或 `PyMySQLSaver.get_tuple(config)`**，而"多轮失忆"几乎百分之百是 `thread_id` 没传或每轮传了不同的值。