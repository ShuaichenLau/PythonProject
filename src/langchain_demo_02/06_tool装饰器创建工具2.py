from langchain.agents import create_agent
from langchain_core.tools import tool

from langchain_demo.my_llm import deepseek_llm

MOCK_EMPLOYEE_DATABASE = {
    "E001": {"name": "张三", "department": "技术部", "position": "高级软件工程师", "email": "zhangsan@company.com"},
    "E002": {"name": "李四", "department": "市场部", "position": "市场经理", "email": "lisi@company.com"},
    "E003": {"name": "王五", "department": "人力资源部", "position": "招聘专员", "email": "wangwu@company.com"},
    "E004": {"name": "鬼剑士", "department": "人力资源部", "position": "招聘专员", "email": "guijianshi@company.com"},
    "E005": {"name": "女鬼剑", "department": "人力资源部", "position": "招聘专员", "email": "nvguijian@company.com"},
}
NAME_INDEX = {rec["name"]: rec for rec in MOCK_EMPLOYEE_DATABASE.values()}
DEPARTMENT_INDEX = {rec["department"]: rec for rec in MOCK_EMPLOYEE_DATABASE.values()}

# @tool("get_employee_info")
@tool
def get_employee_info(employee_str: str) -> str:
    """
    根据员工ID或者员工姓名查询员工的详细信息,包括姓名、职位和部门。
    这里员工ID传进来参数可能是小写, 你需要转换成大写
    Args:
        employee_str(str):员工的ID或者姓名, 例如 "E001"或者员工姓名，例如 "张三"

    Returns:
        str: 员工详细信息的JSON字符串
    """
    print(f"查询员工信息: {employee_str}")

    employee_record = MOCK_EMPLOYEE_DATABASE.get(employee_str)
    if employee_record:
        return employee_record
    elif NAME_INDEX.get(employee_str):
        return NAME_INDEX[employee_str]
    else:
        return "未找到该员工的信息"

@tool
def get_employee_department(employee_str: str) -> str:
    """根据部门信息查询该部门所有的员工
    Args:
        employee_str:员工的部门信息, 例如 "技术部"

    Returns:
        str: 员工详细信息的JSON字符串
    """
    print(f"查询部门信息: {employee_str}")
    # ① 遍历过滤（一条 list comprehension 搞定）
    hits = [
        {"employee_id": eid, **rec}
        for eid, rec in MOCK_EMPLOYEE_DATABASE.items()
        if (rec["department"]) == employee_str
    ]

    if hits:
        return hits
    else:
        all_depts = sorted({rec["department"] for rec in MOCK_EMPLOYEE_DATABASE.values()})
        return (f"未找到「{employee_str}」的员工信息。"
                f"当前可选部门：{'、'.join(all_depts)}。")



agent = create_agent(tools=[get_employee_info, get_employee_department],
             model=deepseek_llm,
             system_prompt="你是一个 helpful的助手，可以查询员工信息。"
             )

# resp = agent.invoke({"messages": [{"role":"user","content":"请帮我查询一下员工[e004]的信息"}]})
resp = agent.invoke({"messages": [{"role":"user","content":"请帮我查询一下[IT部门]有哪些员工"}]})
# 格式化输出所有消息
for msg in resp["messages"]:
    msg.pretty_print()
    reasoning = (msg.additional_kwargs or {}).get("reasoning_content")
    if reasoning:
        print("   💭", reasoning)

