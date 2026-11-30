from langchain.agents import create_agent
from langchain_core.tools import tool

from langchain_demo.my_llm import deepseek_llm


# @tool("get_employee_info")
@tool
def get_employee_info(employee_str: str) -> str:
    """
    根据员工ID或者员工姓名查询员工的详细信息,包括姓名、职位和部门。
    Args:
        employee_str(str):员工的ID或者姓名, 例如 "E001"或者员工姓名，例如 "张三"

    Returns:
        str: 员工详细信息的JSON字符串

    """

    mock_employee_database = {
        "E001": {"name": "张三", "department": "技术部", "position": "高级软件工程师", "email": "zhangsan@company.com"},
        "E002": {"name": "李四", "department": "市场部", "position": "市场经理", "email": "lisi@company.com"},
        "E003": {"name": "王五", "department": "人力资源部", "position": "招聘专员", "email": "wangwu@company.com"},
        "E004": {"name": "鬼剑士", "department": "人力资源部", "position": "招聘专员", "email": "guijianshi@company.com"},
        "E005": {"name": "女鬼剑", "department": "人力资源部", "position": "招聘专员", "email": "nvguijian@company.com"},
    }

    NAME_INDEX = {rec["name"]: rec for rec in mock_employee_database.values()}

    print(f"查询员工信息: {employee_str}")

    employee_record = mock_employee_database.get(employee_str)
    if employee_record:
        return employee_record
    elif NAME_INDEX.get(employee_str):
        return NAME_INDEX[employee_str]
    else:
        return "未找到该员工的信息"


agent = create_agent(tools=[get_employee_info],
             model=deepseek_llm,
             system_prompt="你是一个 helpful的助手，可以查询员工信息。"
             )

resp = agent.invoke({"messages": [{"role":"user","content":"请帮我查询一下员工[鬼剑士]的信息"}]})
# 格式化输出所有消息
for msg in resp["messages"]:
    msg.pretty_print()
    reasoning = (msg.additional_kwargs or {}).get("reasoning_content")
    if reasoning:
        print("   💭", reasoning)

