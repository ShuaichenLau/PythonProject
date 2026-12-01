
# 1. 这种方式定义工具，通过 @tool(args_schema=PydanticModelCls)将这个 Pydantic 模型与工具函数关联。
# 2. PydanticModelCls 需要继承自 BaseModel的类，使用类型提示（如 str, int）和 Field函数来声明每个字段的名称、类型、默认值和描述。每个字段的 description参数至关重要，它直接影响大模型理解参数含义的能力。
# 3. 可以利用 Pydantic 的类型系统进行参数验证，当大模型需要调用工具前，Pydantic 会自动验证参数的类型和有效性。
# 4. 在 convert_ticket_id_to_upper方法中的 cls，代表的是 这个 Pydantic 模型类本身，在这里也就是 TicketQueryInput这个类。@field_validator装饰器将对应方法标记为类方法，类方法的第一个参数约定俗成地命名为 cls，它指向类而不是类的实例。这样，在验证逻辑中如果需要访问类的其他属性或方法，就可以通过 cls来操作。
# 5. json.dumps()是 Python 标准库 json模块中的函数，用于将 Python 对象（如字典、列表）序列化成一个 JSON 格式的字符串。
# (1) ensure_ascii=False: 这个参数默认值为 True，表示所有非 ASCII 字符（如中文）会被转换成 \uXXXX形式的转义序列。设置为 False后，中文、表情符号等字符就能在 JSON 字符串中正常显示，而不是一堆乱码。
# (2) indent=2: 这个参数用于美化输出，使生成的 JSON 字符串具有可读性。数字 2表示使用两个空格作为缩进层级，让结构清晰可见。如果不需要格式化，可设为 None。

import json
from typing import Optional, Literal

from langchain.agents import create_agent
from langchain_core.tools import tool
from pydantic import BaseModel, Field, field_validator

from langchain_demo.my_llm import deepseek_llm

MOCK_TICKETS_DB = [

    {"ticket_id": "TK2025012001", "assigner": "张三", "title": "登录页面加载缓慢", "status": "open",
     "priority": "low"},
    {"ticket_id": "TK2025012002", "assigner": "李四", "title": "用户头像上传失败", "status": "open",
     "priority": "medium"},
    {"ticket_id": "TK2025011901", "assigner": "张三", "title": "支付成功通知未发送", "status": "resolved",
     "priority": "high"},
    {"ticket_id": "TK2025011902", "assigner": "马六", "title": "订单查询接口返回空值", "status": "closed",
     "priority": "high"},
]


# 1.定义复杂工单查询参数模型
class TicketQueryInput(BaseModel):
    """
    工单查询输入参数 - 支持多种筛选条件
    """
    ticket_id: Optional[str] = Field(
        default=None,
        description="工单ID编号"
    )

    assigner: Optional[str] = Field(
        default=None,
        description="负责人姓名"
    )

    status: Optional[Literal["open", "in_progress", "resolved", "closed"]] = Field(
        default=None,
        description="工单状态:open(待处理), in_progress(处理中), resolved(已解决), closed(已关闭)"
    )

    priority: Optional[Literal["low", "medium", "high", "urgent"]] = Field(
        default=None,
        description="优先级:low(低), medium(中), high(高), urgent(紧急)"
    )

    @field_validator("ticket_id")
    def convert_ticket_id_upper(cls, v: Optional[str]) -> Optional[str]:
        """
        将工单ID转换为大写
        """
        return v.upper() if v else None


@tool(args_schema=TicketQueryInput)
def query_tikcets(
        ticket_id: Optional[str] = None,
        assigner: Optional[str] = None,
        status: Optional[str] = None,
        priority: Optional[str] = None,
) -> str:
    """
    查询工单系统,支持多条件筛选.
    此工具用于从工单管理系统检索符合特定条件的工单信息.
    至少需要提供一个筛选条件,否则返回最近创建的工单.
    """

    try:
        filtered_tickets = MOCK_TICKETS_DB

        if ticket_id:
            filtered_tickets = [ticket for ticket in filtered_tickets if ticket["ticket_id"] == ticket_id]
        if assigner:
            filtered_tickets = [ticket for ticket in filtered_tickets if ticket["assigner"] == assigner]
        if status:
            filtered_tickets = [ticket for ticket in filtered_tickets if ticket["status"] == status]
        if priority:
            filtered_tickets = [ticket for ticket in filtered_tickets if ticket["priority"] == priority]

        if not filtered_tickets:
            return "没有找到符合筛选条件的工单。"

        result = {
            "total_count": len(filtered_tickets),
            "tickets": filtered_tickets
        }

        return json.dumps(result, ensure_ascii=False, indent=4)
        # json.dumps 把 Python 的 dict/list 转成 JSON 字符串（dump 是写文件，dumps 是返回字符串）；
        # ensure_ascii=False 让中文保持原样而不是变成 \u5f20\u4e09（省大量 token），
        # indent=4 让嵌套结构带缩进可读（纯排版不改数据）

    except Exception as e:
        return f"查询工单时发生错误哦: {str(e)}"


agent = create_agent(model=deepseek_llm,
                     tools=[query_tikcets],
                     system_prompt="你是一个 helpful的助手，需要根据用户的输入查询工单系统，并返回结果。"
                     )

# resp = agent.invoke({"messages": [{"role": "user",
#                                    "content": "查询工单系统，找出所有负责人为张三的工单。"
#                                    }]})

resp = agent.invoke({"messages": [{"role": "user",
                                   "content": "查询工单系统，找出所有高优先级且已经关闭的工单。"
                                   }]})

print("resp content", resp["messages"][-1].content)

for msg in resp["messages"]:
    msg.pretty_print()
    reasoning = (msg.additional_kwargs or {}).get("reasoning_content")
    if reasoning:
        print("   💭", reasoning)
