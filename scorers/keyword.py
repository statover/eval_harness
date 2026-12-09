"""
关键词匹配评分器
规则：回答命中至少一半（向上取整）的预期关键词，才算通过
优点：速度快、稳定、免费，不需要调用大模型
缺点：只能做精确匹配，判断不了语义相似度
"""

from scorers.common import is_refusal


def score(case: dict, answer: str, trace: dict = None) -> dict:
    """
    关键词评分函数，遵守统一接口
    case：单条测试用例，包含expected或expected_behavior
    answer：模型生成的回答
    trace：链路追踪数据，预留参数，暂时不用
    返回：统一格式的评分结果
    """
    # 第一步：判断是正常题还是拒答题
    # 如果有expected_behavior=refuse，说明是文档外问题，应该拒答
    if case.get("expected_behavior") == "refuse":
        if is_refusal(answer):
            return {
                "pass": True,
                "score": 1.0,
                "reason": "正确拒答，命中拒答关键词"
            }
        else:
            return {
                "pass": False,
                "score": 0.0,
                "reason": "未正确拒答，模型回答了超纲问题"
            }
    
    # 第二步：正常题目，匹配预期关键词
    expected_keywords = case.get("expected", [])
    
    # 没有关键词的情况，直接返回不通过
    if not expected_keywords:
        return {
            "pass": False,
            "score": 0.0,
            "reason": "测试用例未配置预期关键词"
        }
    
    # 转小写，统一格式
    answer_lower = (answer or "").lower()
    # 统计命中了几个关键词
    hit_count = sum(1 for kw in expected_keywords if kw.lower() in answer_lower)
    # 得分 = 命中数 / 总关键词数
    score = hit_count / len(expected_keywords)
    # 默认至少覆盖一半关键词，允许用 min_keyword_hits 在单条用例中覆盖
    default_required_hits = (len(expected_keywords) + 1) // 2
    required_hits = int(case.get("min_keyword_hits", default_required_hits))
    required_hits = max(1, min(required_hits, len(expected_keywords)))
    is_pass = hit_count >= required_hits
    
    return {
        "pass": is_pass,
        "score": round(score, 2),
        "reason": f"命中 {hit_count}/{len(expected_keywords)} 个关键词（通过需至少 {required_hits} 个）"
    }
