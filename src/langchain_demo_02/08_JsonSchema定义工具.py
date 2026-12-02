# 1. Json Schema定义工具方式通过 @tool(args_schema=json_schema_dict)将一个符合 JSON Schema 标准的字典与工具函数关联。
# 2. JSON Schema 是行业标准，用于描述 JSON 数据结构和验证规则。
# (1) type：定义当前数据节点必须是什么数据类型。常见类型有 string, number, integer, boolean, object, array, null。object即是json对象。
# (2) properties：用于定义JSON 对象（Object）中可以包含哪些属性（键），以及每个属性对应的值类型和说明。
# (3) required：当 type为 "object"时使用，是一个数组，列出了对象中必须存在的属性名。本案例中指定为空表示json对象中的属性都是非必须。

import json

from langchain.agents import create_agent
from langchain_core.tools import tool

from langchain_demo.my_llm import deepseek_llm

# 模拟一个简单的图书数据库
MOCK_BOOKS_DB = [{"book_id": "BK1001", "title": "人工智能导论", "author": "张明", "category": "技术"},
                 {"book_id": "BK1002", "title": "机器学习实战", "author": "李华", "category": "技术"},
                 {"book_id": "BK1003", "title": "中国近代史", "author": "王伟", "category": "历史"},
                 {"book_id": "BK1004", "title": "红楼梦", "author": "曹雪芹", "category": "文学"},
                 {"book_id": "BK1005", "title": "经济学原理", "author": "刘强", "category": "经济学"},
                 {"book_id": "BK1006", "title": "文学导论", "author": "张明", "category": "文学"},
                 {"book_id": "BK1007", "title": "Python编程基础", "author": "王丽", "category": "技术"}]

book_query_schema = {
    "type": "object",
    "properties": {
        "title_keyword": {"type": "string", "description": "图书标题关键词,支持模糊匹配"},
        "author": {"type": "string", "description": "作者"},
        "category": {"type": "string",
                     "enum": ["技术", "文学", "历史", "科学", "艺术", "其他"],
                     "description": "图书分类"}
    },
    "required": []
}


@tool(args_schema=book_query_schema)
def query_books(title_keyword: str=None, author: str=None, category: str=None) -> str:
    """
    根据多种条件查询企业图书库中的图书信息.
    此工具用于从企业图书管理系统中检索图书.
    至少需要提供标题关键词、作者或分类中的一个条件
    Args:
        title_keyword: 图书标题关键词,支持模糊匹配
        author: 作者
        category: 图书分类

    Returns:
    图书信息

    """
    filtered_books = MOCK_BOOKS_DB
    try:
        if title_keyword:
            filtered_books = [book for book in filtered_books if title_keyword in book["title"]]
        if author:
            filtered_books = [book for book in filtered_books if book["author"] == author]
        if category:
            filtered_books = [book for book in filtered_books if book["category"] == category]

        return json.dumps({
            "total_count":len(filtered_books),
            "books": filtered_books
        }, indent=4, ensure_ascii=False) if filtered_books else "没有找到匹配的图书"
    except Exception as e:
            return f"发生错误: {e}"



agent = create_agent(tools=[query_books],
                         model=deepseek_llm,
                         system_prompt="你是一个图书查询助手，请根据用户输入的条件查询图书信息。",
                         )


resp = agent.invoke({"messages":[{"role":"user","content":"搜索包含'Python'关键词的图书"}]})

print("resp content", resp["messages"][-1].content)

for msg in resp["messages"]:
    msg.pretty_print()
    reasoning = (msg.additional_kwargs or {}).get("reasoning_content")
    if reasoning:
        print("   💭", reasoning)


# ====== 本次对话 token 统计 ======
total_in = total_out = total_all = 0
for m in resp["messages"]:
    um = getattr(m, "usage_metadata", None)
    if not um:
        continue
    total_in  += um.get("input_tokens", 0)
    total_out += um.get("output_tokens", 0)
    total_all += um.get("total_tokens", 0)

print("=" * 50)
print(f"本次对话消耗 token")
print(f"  输入（prompt）：{total_in}")
print(f"  输出（completion）：{total_out}")
print(f"  合计：{total_all}")


