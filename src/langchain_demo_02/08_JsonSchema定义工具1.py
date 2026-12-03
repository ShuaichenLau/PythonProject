# 1. Json Schema定义工具方式通过 @tool(args_schema=json_schema_dict)将一个符合 JSON Schema 标准的字典与工具函数关联。
# 2. JSON Schema 是行业标准，用于描述 JSON 数据结构和验证规则。
# (1) type：定义当前数据节点必须是什么数据类型。常见类型有 string, number, integer, boolean, object, array, null。object即是json对象。
# (2) properties：用于定义JSON 对象（Object）中可以包含哪些属性（键），以及每个属性对应的值类型和说明。
# (3) required：当 type为 "object"时使用，是一个数组，列出了对象中必须存在的属性名。本案例中指定为空表示json对象中的属性都是非必须。

import json
from typing import Optional

from langchain.agents import create_agent
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from langchain_demo.my_llm import deepseek_llm

SEQ = "、".encode("utf-8")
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
                     "enum": ["技术", "文学", "历史", "科学", "艺术", "编程语言", "其他"],
                     "description": "图书分类"}
    },
    "required": []
}

CATEGORIES = ["技术", "文学", "历史", "科学", "艺术", "编程语言", "其他"]
# ⭐ 独立的 update schema，不是复用查询的
book_update_schema = {
    "type": "object",
    "properties": {
        "book_id": {"type": "string", "description": "图书ID，精确定位（推荐），例如 BK1001"},
        "title": {"type": "string", "description": "标题关键词（模糊），仅在无 book_id 时用于定位"},
        "author": {"type": "string", "description": "作者（精确），仅在无 book_id 时用于定位"},
        "category": {"type": "string", "enum": CATEGORIES, "description": "原分类，仅在无 book_id 时用于定位"},
        "new_title": {"type": "string", "description": "新标题（要改标题时才传）"},
        "new_author": {"type": "string", "description": "新作者（要改作者时才传）"},
        "new_category": {"type": "string", "enum": CATEGORIES, "description": "新分类（要改分类时才传）"},
    },
    "required": [],  # 全部可选，但业务层校验"至少一个新值 + 一个定位条件"
}


# 结构化输出：工单助手最终回答的格式
class BookAnswer(BaseModel):
    """工单助手最终回答"""
    success: bool = Field(description="是否成功完成用户请求")
    book_id: Optional[str] = Field(default=None, description="涉及的book_id")
    title: Optional[str] = Field(default=None, description="图书标题")
    category: Optional[str] = Field(default=None, description="图书类分类")
    author: Optional[str] = Field(default=None, description="图书作者")
    message: str = Field(description="给用户的说明：操作结果或失败原因")


@tool(args_schema=book_query_schema)
def query_books(title_keyword: str = None, author: str = None, category: str = None) -> str:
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
            "total_count": len(filtered_books),
            "books": filtered_books
        }, indent=4, ensure_ascii=False) if filtered_books else "没有找到匹配的图书"
    except Exception as e:
        return f"发生错误: {e}"


@tool(args_schema=book_update_schema)
def update_books(title: str = None, author: str = None, category: str = None,
                 new_title: str = None, new_author: str = None, new_category: str = None,
                 book_id: str = None
                 ) -> str:
    """
    根据多种条件查询企业图书库中的图书信息.
    此工具用于更新图书信息
    定位方式二选一：
      1) book_id 精确定位（推荐，最安全）
      2) title / author / category 组合条件，必须唯一命中，否则拒绝执行
    必须至少提供一个 new_* 字段，否则不做任何修改。
   Args:
        book_id: 图书ID，如 BK1001
        title: 标题关键词，模糊匹配（仅用于定位）
        author: 作者（仅用于定位）
        category: 原分类（仅用于定位）
        new_title: 新标题
        new_author: 新作者
        new_category: 新分类

    Returns:
    图书信息
    """
    # ---------- ① 归一化 ----------
    book_id = (book_id or "").strip().upper() or None
    title = (title or "").strip() or None
    author = (author or "").strip() or None
    category = (category or "").strip() or None

    change = {}
    if new_title and new_title.strip():
        change['title'] = new_title.strip()
    if new_author and new_author.strip():
        change['author'] = new_author.strip()
    if new_category and new_category.strip():
        nc = new_category.strip()
        if nc not in CATEGORIES:
            return f"错误：新分类 {nc} 不在允许的分类列表 {CATEGORIES} 中"
        change['category'] = nc

    if not change:
        return "错误：没有提供任何新值，不会进行任何修改。"

    filtered_books = MOCK_BOOKS_DB

    if book_id:
        filtered_books = [book for book in filtered_books if book["book_id"] == book_id]
    else:
        if not any((title, author, category)):
            return "错误：没有提供定位条件，无法进行修改。"

    # 根据条件过滤图书
    if book_id:
        filtered_books = [book for book in filtered_books if book["book_id"] == book_id]
    if title:
        filtered_books = [book for book in filtered_books if title in book["title"]]
    if author:
        filtered_books = [book for book in filtered_books if book["author"] == author]
    if category:
        filtered_books = [book for book in filtered_books if book["category"] == category]

    if not filtered_books:
        return "没有找到匹配的图书"
    else:
        target = filtered_books[0]
        target.update(change)

    return json.dumps({
        "total_count": len(target),
        "books": target,
        "MOCK_BOOKS_DB": MOCK_BOOKS_DB
    }, indent=4, ensure_ascii=False)


agent = create_agent(tools=[query_books, update_books],
                     model=deepseek_llm,
                     system_prompt="你是一个图书查询助手，请根据用户输入的条件查询图书信息。",
                     )

# 模拟正确的条件看是否会更新数据=>会更新
resp = agent.invoke({"messages": [
    {"role": "user",
     "content": "搜索包含'Python'关键词的图书,作者是王丽,这个书的分类原来是技术,现在改成编程语言.改完后，请返回结果"}]})

print("====" * 20)
print("resp content", resp["messages"][-1].content)
print("====" * 20)

for msg in resp["messages"]:
    msg.pretty_print()
    reasoning = (msg.additional_kwargs or {}).get("reasoning_content")
    if reasoning:
        print("   💭", reasoning)

#  模拟错误的条件看是否会更新数据=>不会更新
resp = agent.invoke({"messages": [
    {"role": "user",
     "content": "搜索包含'Python'关键词的图书,作者是王东丽,这个书的分类原来是技术,现在改成编程语言.改完后，请返回结果"}]})

print("====" * 20)
print("resp content", resp["messages"][-1].content)
print("====" * 20)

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
    total_in += um.get("input_tokens", 0)
    total_out += um.get("output_tokens", 0)
    total_all += um.get("total_tokens", 0)

print("=" * 50)
print(f"本次对话消耗 token")
print(f"  输入（prompt）：{total_in}")
print(f"  输出（completion）：{total_out}")
print(f"  合计：{total_all}")

print("XX" * 50)
print(agent.get_graph().draw_mermaid())