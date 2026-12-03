import time

from langchain.agents import create_agent
from langchain_core.tools import tool
from langgraph.config import get_stream_writer

from langchain_demo.my_llm import deepseek_llm


@tool
def generate_sales_report()-> str:
    """生成销售报告"""
    write = get_stream_writer()
    write({"type":"生成销售报告",
           "message":"开始生成销售报告"
           })

    for i in range(10):
        time.sleep(1)
        write({"type":"生成销售报告",
               "message":f"生成销售报告进行中...{i+1}0%"
               })

    write({"type":"生成销售报告",
               "message":"报告生成完成"})

    return f"销售报告生成完成. 总收入1000.0, 同比增长12%"


@tool
def generate_inventory_report()->str:
    """生成库存报告"""
    write = get_stream_writer()
    write("开始库存分析")
    time.sleep(1)
    write("检查当前库存量")
    time.sleep(1)
    write("生成库存报告")

    return "库存报告生成完成. 总库存量500.0,库存充足无异常"

agent = create_agent(
    model=deepseek_llm,
    system_prompt="你是一个专业的客户服务智能体,负责回答客户关于账户信息、订单历史和促销活动的问题。",
    tools=[generate_inventory_report, generate_sales_report],
)


resp = agent.stream({
    "messages": [
        {"role": "user", "content": "生成销售报告和库存报告"},
    ]
}, stream_mode="custom",
)

print(resp)

for chunk in resp:
    print(chunk)
    print("--" * 30)
