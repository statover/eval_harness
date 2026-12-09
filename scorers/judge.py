"""
LLM评委评分器
规则：让大模型按照固定的评分标准，给回答的语义正确性打分
优点：能判断语义是否匹配，不卡字面表诉，更接近人工测评
缺点：消耗token、速度慢、有轻微随机性
"""

import sys
import os

#计算绝对路径
rag_project_path = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "knowledg_base_rag")
)

#路径存在校验
if not os.path.exists(rag_project_path):
    raise FileNotFoundError(
        f"找不到RAG项目：{rag_project_path}\n请检查文件夹名称和路径是否正确"
    )

#加入Python搜索路径
sys.path.insert(0, rag_project_path)

#强制覆盖向量库配置为绝对路径
from app.config import CHROMA_PERSIST_DIR
import app.config
app.config.CHROMA_PERSIST_DIR = os.path.join(rag_project_path, CHROMA_PERSIST_DIR)

from langchain_deepseek import ChatDeepSeek
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from app.config import DEEPSEEK_API_KEY
from scorers.common import is_refusal

def build_judge_chain():
    """构建LLM评委打分链，固定规则，保证打分标准一致"""
    # 初始化大模型，temperature=0 是关键！
    # 大白话：温度设为0，模型输出就会非常稳定，同一道题每次打分结果基本一致
    # 如果温度高，打分随机性大，评测结果就不可信
    llm = ChatDeepSeek(
        model="deepseek-chat",
        api_key=DEEPSEEK_API_KEY,
        temperature=0
    )

    # 评分提示词：明确规则、明确输出格式，只输出数字
    # 专业上叫「评分量规（rubric）」，规则越固定，打分越稳定
    judge_prompt = ChatPromptTemplate.from_template("""
    你是严格的评测员。请根据【标准答案关键词】判断【AI回答】是否正确、语义是否匹配。
    
    评分规则（满分1分）：
    1.0分：回答语义完全正确，核心意思和标准答案一致
    0.5分：回答部分正确，核心信息有缺失
    0.0分：回答完全错误、和问题无关、或者答非所问
    
    要求：
    1. 只判断语义，不纠结字面表述，意思对就算对
    2. 只输出一个数字分数，不要任何解释、不要任何多余文字
    3. 严格按规则打分，不要放宽标准
    
    标准答案关键词：
    {expected}
    
    AI回答：
    {answer}
    
    分数：
    """)

    #用LCEL串成链：提示词 -> 大模型 -> 解析字符串 -> 转成浮点数
    chain = (
        judge_prompt
        | llm
        | StrOutputParser()
        | (lambda x: float(x.strip()))
    )
    return chain

def score(case: dict, answer: str, trace: dict = None) -> dict:
    """
    LLM评委打分函数，遵守统一评分器接口
    case：测试用例，包含expected关键词列表
    answer：模型生成的回答
    trace：链路数据，预留
    返回：统一格式的结果
    """

    #拿到标准答案关键词
    expected_keywords = case.get("expected", [])
    #拼成字符串
    expected_text = "、".join(expected_keywords)

    # 处理拒答题：如果是期望拒答的题，直接判断有没有拒答关键词
    if case.get("expected_behavior") == "refuse":
        if is_refusal(answer):
            return {"pass": True, "score": 1.0, "reason": "LLM评委判定：正确拒答"}
        else:
            return {"pass": False, "score": 0.0, "reason": "LLM评委判定：未正确拒答"}

    #正常题：调用大模型打分
    try:
        judeg_chain = build_judge_chain()
        #对回答进行评分，对照标准答案
        score_value = judeg_chain.invoke({ 
            "expected": expected_text, #标准答案
            "answer": answer           #AI的回答
        })

        #大于等于0.6就算通过，宽松一点，语义对就行
        is_pass = score_value >= 0.6

        return {
            "pass": is_pass, #是否通过
            "score": round(float(score_value), 2),
            "reason": f"LLM评委打分：{score_value:.2f}/1.0"
        }

    except Exception as e:
        # 大模型调用失败，返回0分，记原因
        return {
            "pass": False,
            "score": 0.0,
            "reason": f"LLM评委调用失败：{str(e)}"
        }
