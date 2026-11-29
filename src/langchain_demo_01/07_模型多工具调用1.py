
# 大模型根据工具调用结果进行回复,完整的调用流程包括4个步骤
# 1.模型绑定工具,通过model.bind_tools([...])绑定一个或多个工具
# 2.模型生成工具调用请求:用户输入问题,如果调用工具,模型返回工具调用信息(如工具名称和参数)
# 3.开发者手动执行工具:用户从响应中提取工具调用信息并且手动调用对应的工具
# 4.将工具执行结果传递给模型生成最终结果:将之前用户提问内容和手动执行工具结果返回模型,模型最终生成回复

import json
import re
import time
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

import requests
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool

from langchain_demo.my_llm import deepseek_llm

SYSTEM = """回答股票/新闻问题时遵守：
1. 数字必须与工具返回完全一致，禁止四舍五入或推测。
2. 新闻只有标题、没有正文，禁止根据标题推断细节（如"复职"的具体原因）。
3. 若多条新闻互相矛盾，必须并列呈现并提示用户核实，不要自行调和。
4. 工具返回"数据源不可用"时，立即停止重试，直接告知用户并基于已有信息作答。
5. 必须标注新闻日期；超过 90 天的信息要提示可能过时。
6. 结尾加"不构成投资建议"。
7. 只有当用户明确询问股价/价格/涨跌时才调用 get_stock_price；
   询问新闻时只调 search_news，不要主动补充股价。"""

message=[SystemMessage(content=SYSTEM)]


# 公司名 → 腾讯代码（us=美股, sh/sz=A股, hk=港股）
NAME2CODE = {
    "苹果公司": "usAAPL", "微软公司": "usMSFT", "谷歌公司": "usGOOGL",
    "贵州茅台": "sh600519", "平安银行": "sz000001", "腾讯": "hk00700",
}

def _dedup(items: list[tuple[str, str]], limit: int) -> list[tuple[str, str]]:
    """标题去重：去掉标点后取前 15 字做指纹，重复的只留最新一条"""
    seen, out = set(), []
    for d, t in items:                     # items 已按时间倒序
        # 归一化：去标点、去书名号、去「腾讯/腾讯控股」等前缀重复
        norm = re.sub(r"[《》「」【】（）()｜|，,。：:、\s]", "", t)
        norm = re.sub(r"^(腾讯控股|腾讯)", "", norm)     # 归一化主体名
        fp = norm[:15]
        if fp in seen:
            continue
        seen.add(fp)
        out.append((d, t))
        if len(out) >= limit:
            break
    return out

# 获取指定公司的股票价格信息。
@tool
def get_stock_price(company: str, timeframe: str = "today") -> str:
    """获取指定公司的股票价格信息。

    Args:
        company: 公司名称或行情代码，例如 "苹果公司"、"贵州茅台"、"usAAPL"
        timeframe: 时间范围，可选 today（今日）、week（本周）、month（本月）
    """
    code = NAME2CODE.get(company.strip(), company.strip())

    try:
        resp = requests.get(
            f"https://qt.gtimg.cn/q={code}",
            timeout=10,
            headers={"User-Agent": "Mozilla/5.0"},
        )
        resp.encoding = "gbk"          # 关键：腾讯返回 GBK
        text = resp.text

        if '="' not in text or "v_pv_none" in text:
            return f"未找到「{company}」的行情数据，请确认公司名或代码（如 sh600519 / usAAPL）。"

        f = text.split('="')[1].rstrip('";').split("~")

        name    = f[1]                 # 名称
        current = float(f[3])          # 当前价
        prev    = float(f[4])          # 昨收
        high    = float(f[33])         # 最高
        low     = float(f[34])         # 最低
        change  = float(f[31])         # 涨跌额
        chg_pct = float(f[32])         # 涨跌幅 %
        dt      = f[30]                # 时间 2024-01-15 15:00:00

        return (
            f"{name}（{code}）最新行情：\n"
            f"最新价：{current:.2f}\n"
            f"昨收：{prev:.2f}\n"
            f"涨跌：{change:+.2f}（{chg_pct:+.2f}%）\n"
            f"今日区间：最高 {high:.2f}，最低 {low:.2f}\n"
            f"数据时间：{dt}\n"
            f"数据仅供参考，不构成投资建议。"
        )

    except Exception as e:
        return f"查询「{company}」股票失败：{type(e).__name__}: {e}"




UA = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/122.0 Safari/537.36"),
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Referer": "https://so.eastmoney.com/",
}


def _search_eastmoney(keyword: str, limit: int) -> list[tuple[str, str]]:
    """东方财富搜索：返回 [(日期, 标题), ...]，按时间倒序"""
    param = {
        "uid": "", "keyword": keyword, "type": ["cmsArticleWebOld"],
        "client": "web", "clientType": "web", "clientVersion": "curr",
        "param": {"cmsArticleWebOld": {
            "searchScope": "default", "sort": "default",
            "pageIndex": 1, "pageSize": max(limit, 5),
            "preTag": "<em>", "postTag": "</em>",
        }},
    }
    resp = requests.get(
        "https://search-api-web.eastmoney.com/search/jsonp",
        params={"cb": "cb", "param": json.dumps(param, ensure_ascii=False)},
        timeout=10, headers=UA,
    )
    resp.raise_for_status()

    txt = resp.text
    i, j = txt.find("("), txt.rfind(")")
    data = json.loads(txt[i + 1:j])
    if data.get("code") != 0:
        raise RuntimeError(f"东财返回 code={data.get('code')} msg={data.get('msg')}")

    out = []
    for it in data["result"].get("cmsArticleWebOld") or []:
        title = (it.get("title") or "").replace("<em>", "").replace("</em>", "").strip()
        if not title:
            continue
        out.append((str(it.get("date", ""))[:10], title))
    return out


def _search_google(keyword: str, limit: int) -> list[tuple[str, str]]:
    """Google News RSS 兜底（国内可能不通，仅作降级）"""
    resp = requests.get(
        "https://news.google.com/rss/search",
        params={"q": keyword, "hl": "zh-CN", "gl": "CN", "ceid": "CN:zh-Hans"},
        timeout=10, headers=UA,
    )
    resp.raise_for_status()
    root = ET.fromstring(resp.content)
    out = []
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        if not title:
            continue
        try:
            d = parsedate_to_datetime(it.findtext("pubDate") or "").strftime("%Y-%m-%d")
        except Exception:
            d = ""
        out.append((d, title[:80]))
        if len(out) >= limit:
            break
    return out


_NEWS_CACHE: dict[str, tuple[float, str]] = {}
CACHE_TTL = 300           # 5 分钟


@tool
def search_news(company: str, limit: int = 5) -> str:
    """搜索指定公司的财经新闻。

    Args:
        company: 公司名称或关键词，例如 "腾讯游戏"、"英伟达"、"比亚迪"
        limit: 返回的新闻条数，默认 5，最多 10
    """
    limit = max(1, min(int(limit), 10))
    key = f"{company.strip()}|{limit}"

    # ① 缓存（成功/失败都缓存，避免反复打网络）
    if key in _NEWS_CACHE:
        ts, cached = _NEWS_CACHE[key]
        if time.time() - ts < CACHE_TTL:
            return cached

    keyword = company.strip()        # ② 东财本身就是财经站，不要额外加词稀释
    items, errors = [], []

    for name, fn in (("东财", _search_eastmoney), ("Google", _search_google)):
        try:
            items = fn(keyword, limit)
            if items:
                break
            errors.append(f"{name}: 无结果")
        except Exception as e:
            errors.append(f"{name}: {type(e).__name__}")

    if not items:
        result = (f"【数据源不可用】无法获取「{company}」的新闻"
                  f"（{'；'.join(errors)}）。\n"
                  "⚠️ 请勿重复调用本工具，请直接基于已有信息作答，"
                  "并告知用户新闻检索暂时失败。")
    else:
        items = _dedup(items, limit)
        lines = [f"- [{d or '日期未知'}] {t}" for d, t in items[:limit]]
        result = f"「{company}」最新 {len(lines)} 条新闻：\n" + "\n".join(lines)

    _NEWS_CACHE[key] = (time.time(), result)
    return result



tools = [get_stock_price,search_news]

model_with_tools = deepseek_llm.bind_tools(tools)
# human_message = HumanMessage(content="英伟达Nvdia最近有什么重大新闻?")
human_message = HumanMessage(content="腾讯游戏最近有什么重大新闻?")

message.append(human_message)
while True:
    response = model_with_tools.invoke(message)
    message.append(response)

    if response.tool_calls:
        for tool_call in response.tool_calls:
            if tool_call["name"] == "get_stock_price":
                stock_result = get_stock_price.invoke(tool_call)
                print("stock_result",stock_result)
                message.append(stock_result)
            if tool_call["name"] == "search_news":
                news_result = search_news.invoke(tool_call)
                print("news_result",news_result)
                message.append(news_result)
    else:
        print("final_response",response.content)
        print("没有工具调用,直接返回输出答案",response.content)
        break

print("response",response)
print(response.content)



print("===="*10)

for m in message:
    print(f"{type(m).__name__:12s} | tool_call_id={getattr(m, 'tool_call_id', '-')}"
          f" | content={str(m.content)[:60]!r}")