https://cloud.fynote.com/share/d/AyWXMhzG

https://cloud.fynote.com/share/d/AyWXMhzG#3-5-2-3--ToolStrategy%E9%94%99%E8%AF%AF%E5%A4%84%E7%90%86_224


3.6 Agent异步调用
LangChain Agent 通过 agent.ainvoke(...)方法支持异步调用，其底层基于 Python 的 asyncio库。该机制的核心优势在于，当 Agent 执行过程中需要调用外部工具（如查询网络或访问数据库）时，异步版本不会阻塞以等待结果返回，而是会暂停当前任务，将 CPU 控制权交还给事件循环，以执行其他就绪的任务。待相应的 I/O 操作完成后，事件循环再调度该 Agent 继续执行。

这种基于事件循环的异步调度机制，能显著提升需要集成多个外部服务或API 的 Agent 的执行效率。例如，当一个旅行规划Agent需要同时查询航班、酒店和天气时，异步机制允许在等待这些外部API返回结果的期间，事件循环能够去执行程序中的其他就绪任务，从而避免CPU空闲等待，大幅提升整体效率。

3.7. Agent流式输出及模式
3.7.1. Agent流式输出
LangChain 实现了一套强大的流式传输系统，用于实时显示 Agent 运行过程中的更新。流式传输通过渐进式显示输出（即使在完整响应准备好之前）来显著改善用户体验，特别是在处理 LLM 延迟时尤其有效。
流式输出好处：
大型语言模型生成完整响应通常需要几秒钟时间，对于长输出可能达到10-20 秒,用户期望即时反馈，流式传输让等待过程更加可控。
相比非流式传输需要用户长时间等待完整响应，流式传输可以立即显示文字逐渐出现的效果，大幅降低用户的等待焦虑。
Agent中可以通过调用“stream”来启用流式输出结果。如下案例是一个查询客户信息的Agent，该Agent可以调用“query_customer_data”（查询客户基本信息）、“check_order_history”（检查历史订单）、“get_current_promotions”（获取当前促销活动）三个工具进行用户信息查询。具体代码如下：


def check_order_history(customer_id: str) -> Dict[str, Any]:
# │   │                  │             │  │
# │   │                  │             │  └─ ③ 返回值类型注解
# │   │                  │             └──── ② 箭头，表示"返回"
# │   │                  └────────────────── ① 参数名 : 参数类型
# │   └─────────────────────────────────────── 函数名
# └──────────────────────────────────────────── 定义函数的关键字

def f() -> Dict[str, Any]:
    return {
        "customer_id": "C001",      # str
        "order_count": 5,           # int
        "total": 199.9,             # float
        "items": ["A", "B"],        # list
        "extra": None,              # None
    }
# 全部合法 —— 因为值是 Any

// Java：强制、编译期检查、写错编译不过
Map<String, Object> checkOrderHistory(String customerId) { ... }




3.7.2. Agent流式输出模式
Agent默认输出模式是“模型思考-工具调用”ReAct循环调用，最终输出大模型结果，除了这种输出模式外，Agent还支持如下输出模式：values、updates（默认）、messages、custom、checkpoints、tasks、debug，这些模式都是通过“Agent.stream(...,stream_mode=指定模式，默认为None,...)”来指定。

3.7.2.1. values输出模式
当stream_mode设置为values模式时，每个步骤执行后，都会输出完整的状态信息，适用于每一步都要获取完整状态、状态持久化场景。

3.7.2.2. updates输出模式
这种模式就是默认模式。该模式中，每个步骤执行后，只增量更新状态中发生变化的内容，用于监控Agent 执行进度，例如观察Agent决定调用工具、工具执行结果等步骤。


3.7.2.3. messages输出模式
该模式中会输出流式返回的Token以及相关的元数据（如：来自哪个节点），可以用在实现类似 ChatGPT 的打字机效果场景，为聊天机器人等交互式应用提供最佳的实时体验。

3.7.2.4. tasks输出模式
该模式会输出当前task任务信息，包含任务的id和错误信息，该模式用于监控任务的生命周期

3.7.2.5. debug输出模式
该模式与tasks模式类似，比task模式多输出任务步骤、时间戳、task类型（task/task_result），该模式用于调试、监控task任务的生命周期。
3.7.2.6. checkpoints输出模式
该模式中，每当检查点（checkpoint）被创建时会触发输出，输出包含检查点中的状态，用于需要状态持久化、工作流恢复或分布式执行跟踪的高级场景。

3.7.2.7. custom输出模式
开发者通过get_stream_writer在工具或节点内部自定义发送的数据，用于输出业务逻辑相关的进度信息（如“已处理10/100条记录”）、自定义日志或指标。

3.7.3. 流式输出模式总结
如下是LangChain Agent输出模式对比：

我们可以根据不同的目标来选择不同的输出模式，例如：实现实时对话交互，优先选择message模式；观察Agent的思考与执行步骤，优先选择update模式；需要查看每一步状态优先选择values/tasks/debug模式；在工具执行时输出自定义业务日志优先选择custom模式。

此外，以上这些模式还可以组合使用，例如，可以同时指定stream_mode=[“tasks”，“updates”],这样在同一个循环里既能查看Agent task任务执行内容，又能显示Agent每步的更新。
