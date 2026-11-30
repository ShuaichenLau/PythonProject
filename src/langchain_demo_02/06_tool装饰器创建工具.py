from langchain.agents import create_agent
from langchain_core.tools import tool

from langchain_demo.my_llm import deepseek_llm


@tool("get_employee_info")
def get_employee_info(employee_id: str) -> str:
    """
    根据员工ID查询员工的详细信息,包括姓名、职位和部门。
    Args:
        employee_id(str):员工的唯一标识ID, 例如 "E001"

    Returns:
        str: 员工详细信息的JSON字符串

    """

    mock_employee_database = {
        "E001": {"name": "张三", "department": "技术部", "position": "高级软件工程师", "email": "zhangsan@company.com"},
        "E002": {"name": "李四", "department": "市场部", "position": "市场经理", "email": "lisi@company.com"},
        "E003": {"name": "王五", "department": "人力资源部", "position": "招聘专员", "email": "wangwu@company.com"}
    }

    print(f"查询员工信息: {employee_id}")

    employee_record = mock_employee_database.get(employee_id)
    if employee_record:
        return employee_record
    else:
        return f"{employee_id}员工信息不存在"


agent = create_agent(tools=[get_employee_info],
             model=deepseek_llm,
             system_prompt="你是一个 helpful的助手，可以查询员工信息。"
             )

resp = agent.invoke({"messages": [{"role":"user","content":"请帮我查询一下员工[E002]的信息"}]})
# 格式化输出所有消息
for msg in resp["messages"]:
    msg.pretty_print()
    reasoning = (msg.additional_kwargs or {}).get("reasoning_content")
    if reasoning:
        print("   💭", reasoning)

