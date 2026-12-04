# LangChain Demo / Python 学习仓库

一个用于学习 **Python 基础** 与 **LangChain / LangGraph Agent 开发** 的实践型代码仓库。
所有示例都可以直接运行，按目录循序渐进：从 Python 语法、进阶特性（装饰器、协程、网络编程、多进程/多线程），
到 LangChain 的模型调用、结构化输出、工具定义、Agent 构建、流式输出与短期记忆。

---

## 项目结构

```
src/
├── python初级/          # Python 入门：循环、函数、类、继承、异常、文件、模块与测试
├── python高级/          # 进阶：时间处理、迭代器/生成器、闭包、装饰器、正则、
│                        #       UDP/TCP 网络编程、多进程、多线程、asyncio 协程
├── python高级1/         # 网络编程实战：自定义协议、聊天服务端/客户端
├── mysql/               # PyMySQL 数据库连接与通用工具（连接池式 contextmanager）
├── demo/                # 小型综合示例：学生类、OMS 订单数据访问层、数据库测试
├── langchain_demo/      # 模型初始化：同步/批量/流式/异步调用，多厂商 LLM 封装
├── langchain_demo_01/   # 模型能力：结构化输出、工具调用、输出解析器、推理模型、限流
├── langchain_demo_02/   # Agent 构建：静态/动态 Agent、提示词、三种工具定义方式、错误处理
├── langchain_demo_03/   # Agent 运行：异步调用与流式输出（values/updates/messages/tasks/
│                        #             debug/checkpoints/custom 各种模式）
└── langchain_demo_04/   # Agent 短期记忆：内存存储、数据库存储、自定义状态、工具读写记忆
```

每个 `langchain_demo_0X` 目录下都附有对应的 `readme.md`，记录了该阶段的知识点与学习笔记。

---

## 学习路线

| 阶段 | 目录 | 主要内容 |
| --- | --- | --- |
| 1 | `python初级` | 语法基础、面向对象、异常与文件、单元测试 |
| 2 | `python高级` / `python高级1` | 生成器、装饰器、正则、Socket、多进程、多线程、协程 |
| 3 | `langchain_demo` | 创建 LLM 实例、批量与流式调用、异步调用、`.env` 配置管理 |
| 4 | `langchain_demo_01` | Pydantic / TypedDict / JSON Schema 结构化输出、工具调用、输出解析器 |
| 5 | `langchain_demo_02` | Agent 的创建与工具定义（`@tool`、Pydantic、JSON Schema）、错误处理策略 |
| 6 | `langchain_demo_03` | `ainvoke` 异步、`stream` 流式输出与多种 stream mode |
| 7 | `langchain_demo_04` | 短期记忆（checkpointer）、内存 / MySQL 持久化、自定义状态与记忆读写 |

---

## 环境准备

### 1. 创建虚拟环境

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
```

> 也可以使用 conda（笔记中使用的环境名：`langchain_v1.2`）。

### 2. 安装依赖

```bash
pip install langchain langchain-core langchain-community langgraph \
            langchain-deepseek langchain-openai python-dotenv pymysql
```

> 不同示例用到的依赖略有差异，按需安装即可；数据库示例还需要
> `langgraph-checkpoint-mysql`、`cryptography` 等。

### 3. 配置环境变量

项目通过 `python-dotenv` 读取 `src/.env` 文件。请在 `src/` 目录下新建 `.env`：

```dotenv
# DeepSeek
DEEPSEEK_API_KEY=your_deepseek_api_key
DEEPSEEK_BASE_URL=https://api.deepseek.com

# 智谱 AI
ZHIPUAI_API_KEY=your_zhipuai_api_key
ZHIPUAI_BASE_URL=https://open.bigmodel.cn/api/paas/v4

# ZenMux（OpenAI 兼容网关）
ZENMUX_API_KEY=your_zenmux_api_key
ZENMUX_BASE_URL=https://zenmux.ai/api/v1
```

> ⚠️ `.env` 中保存的是私密凭据，请勿提交到 Git 仓库。

环境变量统一由 `src/langchain_demo/env_utils.py` 加载并导出，各示例通过
`my_llm.py` 中的 `deepseek_llm` / `deepseek_pro_llm` 等实例直接使用。

### 4. 数据库（可选）

`mysql/database_db.py` 与 `langchain_demo_04` 的数据库记忆示例依赖本地 MySQL：

```python
DB_CONFIG = dict(host="127.0.0.1", port=3306, user="root",
                 password="***", database="mall", charset="utf8mb4")
```

请根据自己的实例修改 `DB_CONFIG`（注意端口、库名与字符集）。

---

## 运行示例

```bash
# 进入 src 目录后运行，保证 .env 与相对路径可用
cd src

# 基础模型调用
python langchain_demo/quick_start.py

# 结构化输出
python langchain_demo_01/01_pydantic_structured_output_code.py

# 构建 Agent
python langchain_demo_02/01_静态模型构建Agent.py

# 流式输出
python langchain_demo_03/02_agent流式输出及模式.py

# Agent 短期记忆
python langchain_demo_04/01_agent短期记忆.py
```

部分示例包含网络请求或数据库访问，运行前请确认网络可用、数据库已启动。

---

## 知识点速览

- **模型调用**：`invoke` / `batch` / `stream` / `ainvoke` 四种调用方式及各自适用场景
- **结构化输出**：Pydantic 模型、TypedDict、JSON Schema 三种方式，配合 `with_structured_output`
- **工具（Tool）**：`@tool` 装饰器、Pydantic 模型定义、JSON Schema 定义
- **Agent**：静态模型绑定 / 动态模型选择、SystemMessage 与动态提示词
- **错误处理**：`ToolStrategy`、自定义错误处理函数、工具异常兜底
- **流式输出**：`values` / `updates` / `messages` / `custom` / `tasks` / `debug` / `checkpoints` 模式
- **短期记忆**：`thread_id` 线程隔离、`InMemorySaver` / MySQL checkpointer、自定义状态、工具读写记忆

---

## 参考资源

- [LangChain 官方文档](https://reference.langchain.com/python/langchain/agents)
- [LangChain 中文网](https://www.langchain.com.cn/docs/integrations/providers/)
- [LangGraph 文档](https://docs.langchain.com/oss/python/releases/changelog)
- [Python 官方文档](https://docs.python.org/zh-cn/3/)

---

## 说明

本仓库的所有代码仅用于学习与演示，未针对生产环境做加固（如异常重试、连接池、密钥管理等），
请勿直接用于线上业务。
