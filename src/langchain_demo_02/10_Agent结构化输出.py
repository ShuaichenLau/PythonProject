# 模拟工单数据库
import json
import random
from typing import Optional

from langchain.agents import create_agent
from langchain.agents.middleware import wrap_tool_call
from langchain.agents.structured_output import ToolStrategy
from langchain_core.messages import ToolMessage
from langchain_core.tools import tool, ToolException
from pydantic import BaseModel, Field

from langchain_demo.my_llm import deepseek_llm

TICKET_DATABASE = {"T001": {"title": "登录问题", "status": "处理中", "assignee": "张三"},
                   "T002": {"title": "支付失败", "status": "已解决", "assignee": "李四"},
                   "T003": {"title": "页面加载慢", "status": "待处理", "assignee": "王五"}}

# 结构化输出：工单助手最终回答的格式
class TicketAnswer(BaseModel):
    """工单助手最终回答"""
    success: bool = Field(description="是否成功完成用户请求")
    ticket_id: Optional[str] = Field(default=None, description="涉及的工单ID")
    title: Optional[str] = Field(default=None, description="工单标题")
    status: Optional[str] = Field(default=None, description="工单当前或更新后的状态")
    assignee: Optional[str] = Field(default=None, description="负责人")
    message: str = Field(description="给用户的说明：操作结果或失败原因")


@tool
def query_ticket(ticket_id: str) -> str:
    """
    根据工单ID查询工单详情信息
    Args:
        ticket_id:工单ID

    Returns:
        工单详情的JSON字符串

    """

    if random.random() < 0.5:
        raise ConnectionError("数据库连接超时,请稍后重试")

    if ticket_id not in TICKET_DATABASE:
        raise ToolException(f"工单ID{ticket_id}不存在")

    ticket = TICKET_DATABASE[ticket_id]
    return json.dumps(ticket, ensure_ascii=False, indent=4)


@tool
def update_ticket(ticket_id: str, new_status: str) -> str:
    """
    更新工单状态
    Args:
        ticket_id:工单ID
        new_status:工单新状态

    Returns:
        更新成功后的消息

    """

    valid_status = ["待处理", "处理中", "已解决", "已关闭"]
    if new_status not in valid_status:
        raise ToolException(f"状态必须是:{','.join(valid_status)}")

    if ticket_id not in TICKET_DATABASE:
        raise ToolException(f"工单ID{ticket_id}不存在")

    if random.random() < 0.2:
        raise PermissionError("权限不足,只有管理员可以修改工单状态")

    ticket = TICKET_DATABASE[ticket_id]
    ticket["status"] = new_status
    return (json.dumps(ticket, ensure_ascii=False, indent=4) + "\n"
            + f"工单{ticket_id}状态已更新为{new_status}")


@wrap_tool_call
def intelligent_error_handler(request, handler):
    """ 智能错误处理: 根据错误类型返回不同的指导信息"""
    try:
        return handler(request)
    except ConnectionError as e:
        return ToolMessage(content=f"系统暂时繁忙,{str(e)},请稍后重试",
                           tool_call_id=request.tool_call["id"]
                           )
    except PermissionError as e:
        return ToolMessage(content=f"权限限制,{str(e)},只有管理员可以修改工单状态",
                           tool_call_id=request.tool_call["id"]
                           )
    except ToolException as e:
        return ToolMessage(content=f"输入验证失败,{str(e)},请稍后重试",
                           tool_call_id=request.tool_call["id"]
                           )
    except Exception as e:
        return ToolMessage(content=f"调用工具错误:请检查输入参数并重试.({str(e)})",
                           tool_call_id=request.tool_call["id"]
                           )



# 对于不支持原生结构化输出的模型，LangChain采用“ToolStrategy”工具调用的方式实现结构化输出。
# 此策略兼容绝大多数支持工具调用的现代模型，其核心原理是动态创建一个"虚拟工具"，该工具的输入参数对应着期望的数据结构。
# 当模型需要生成最终答案时，系统会引导模型"调用"这个虚拟工具，从而间接产生符合要求的结构化数据。
# response_format=TicketAnswer #策略指定方式
# response_format = ToolStrategy(TicketAnswer)
agent = create_agent(tools=[query_ticket, update_ticket], middleware=[intelligent_error_handler],
                     model=deepseek_llm,
                     system_prompt="你是一个企业客服工单系统助手,可以帮助用户查询和更新工单状态."
                                   "当工具调用失败时,你会收到明确的错误提示,请根据错误提示进行相应的处理。",
                     # response_format=TicketAnswer #策略指定方式
                     response_format=ToolStrategy(TicketAnswer)

                     )


def test_error():
    """
    测试各种错误场景
    Returns:

    """
    test_cases = [
        "查询工单T001",
        "查询工单T002",
        "查询工单T003",
        "更新工单T001状态为待处理",
        "更新工单T002状态为待处理",
        "更新工单T003状态为待处理",
        "更新工单T001状态为处理中",
        "更新工单T002状态为处理中",
        "更新工单T003状态为处理中",
        "更新工单T001状态为已解决",
        "更新工单T002状态为已解决",
        "更新工单T003状态为已解决",
        "更新工单T001状态为已关闭",
        "更新工单T002状态为已关闭",
        "更新工单T003状态为已关闭",
        "更新工单T004状态为待处理",
    ]

    for test_case in test_cases:
        try:
            resp = agent.invoke({"messages": [{"role": "user", "content": test_case}]})
            print(f"Test Case: {test_case}")
            print(f"Response: {resp['messages'][-1].content}")
        except Exception as e:
            print(f"Test Case: {test_case} ====  Error: {str(e)}")
        print("----" * 40)



if __name__ == '__main__':
    test_error()

# resp = agent.invoke({"messages": [{"role": "user", "content": "查询工单T001"}]})
# print(resp["messages"][-1].content)
