"""评分器共用的判定规则。"""

REFUSAL_KEYWORDS = [
    "没有相关信息",
    "暂无",
    "不知道",
    "无法回答",
    "无法知道",
    "知识库中没有",
    "不包含",
    "不确定",
    "请输入",
    "无法提供",
]


def is_refusal(answer: str) -> bool:
    """判断回答是否表达了拒答，三个评分器统一使用。"""
    answer_lower = (answer or "").lower()
    return any(keyword.lower() in answer_lower for keyword in REFUSAL_KEYWORDS)
