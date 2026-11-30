import requests
from langchain_core.tools import tool


@tool
def get_weather(location: str) -> str:
    """获取指定城市的实时天气信息。"""
    try:
        resp = requests.get(
            f"https://wttr.in/{location}",
            params={"format": "j1", "lang": "zh"},
            timeout=10,
            headers={"User-Agent": "curl/8.0"},   # wttr.in 对 UA 敏感，必须带
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        return f"查询{location}天气失败：{e}"

    cur = data["current_condition"][0]
    desc = cur["lang_zh"][0]["value"] if cur.get("lang_zh") else cur["weatherDesc"][0]["value"]
    return (
        f"{location}当前天气：{desc}，"
        f"气温 {cur['temp_C']}°C（体感 {cur['FeelsLikeC']}°C），"
        f"湿度 {cur['humidity']}%，"
        f"风速 {cur['windspeedKmph']} km/h，"
        f"能见度 {cur['visibility']} km。"
    )


if __name__ == "__main__":
    print(get_weather("北京"))