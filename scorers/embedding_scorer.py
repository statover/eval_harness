import sys
import os

rag_root = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "knowledg_base_rag")
)
if rag_root not in sys.path:
    sys.path.insert(0, rag_root)

"""
向量相似度评分器
规则：把回答和标准答案都转成向量，计算余弦相似度，语义越接近分数越高
优点：比关键词灵活，支持同义表述；比LLM快，免费，不消耗token
缺点：只能判断语义相似度，判断不了逻辑对错、事实准确性
"""

import numpy as np
from app.embedding import embeddings
from scorers.common import is_refusal

def cosine_similarity(vec1, vec2):
    """
    计算两个向量的余弦相似度
    """
    #计算向量的点积
    dot_product = np.dot(vec1, vec2)
    #计算两个向量的模长
    norm1 = np.linalg.norm(vec1)
    norm2 = np.linalg.norm(vec2)
    #防止除零错误
    if norm1 == 0 or norm2 == 0:
        return 0.0
    #余弦相似度 = 点积 / (模长乘积)
    return dot_product / (norm1 * norm2)

def score(case: dict, answer: str, trace: dict = None) -> dict:
    """
    向量相似度打分函数，遵守统一接口
    case: 测试用例，包含expected关键词
    answer: 模型回答
    返回：统一格式结果
    """

    expected_keywords = case.get("expected", [])
    #把关键词拼成一句完整的参考文本
    expected_text = "，".join(expected_keywords)

    #处理拒答题
    if case.get("expected_behavior") == "refuse":
        if is_refusal(answer):
            return {"pass": True, "score": 1.0, "reason": "向量判定：正确拒答"}
        else:
            return {"pass": False, "score": 0.0, "reason": "向量判定：未正确拒答"}

    #正常题：分别把回答和标准答案转向量
    try:
        # embed_query 把单段文本转成向量
        answer_vec = embeddings.embed_query(answer)
        expected_vec = embeddings.embed_query(expected_text)

        sim = cosine_similarity(answer_vec, expected_vec)

        #相似度大于0.7就算通过，语义基本一致
        is_pass = sim >= 0.6

        return {
            "pass": is_pass,
            "score": round(float(sim), 4),
            "reason": f"向量余弦相似度：{sim:.4f}"
        }
    
    except Exception as e:
        return {
            "pass": False,
            "score": 0.0,
            "reason": f"向量计算失败：{str(e)}"
        }
