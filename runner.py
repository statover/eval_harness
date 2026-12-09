#评测运行器 + 跑通最小闭环
import sys
import os

#计算RAG项目的绝对路径
#__file__是当前脚本的路径，往上退一级就是 agent_study 根目录，再进RAG项目文件
rag_project_path = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "knowledg_base_rag")
)

#路径存在校验，找不到直接报明确错误，不用等导入失败
if not os.path.exists(rag_project_path):
    raise FileNotFoundError(
        f"找不到RAG项目：{rag_project_path}\n请检查文件夹名称和路径是否正确"
    )
#加入Python搜索路径，插在最前面的优先级最高
sys.path.insert(0, rag_project_path)

# 4. 提前修改向量库配置为绝对路径
# 注意：这里只导入config模块，不导入其他业务模块，保证路径先改好
from app.config import CHROMA_PERSIST_DIR
import app.config
# 强制覆盖为RAG项目里的绝对路径，避免在当前目录生成空库
app.config.CHROMA_PERSIST_DIR = os.path.join(rag_project_path, CHROMA_PERSIST_DIR)

# ========== 第二步：再导入所有业务模块 ==========
# 符合PEP8规范：标准库 → 第三方库 → 本地模块，分层清晰
import time
import json
import argparse #Python标准库的的命令行参数解析工具
from trace import TraceManager 

# 本地工具模块
from case_loader import load_cases
from scorers.keyword import score as keyword_scorer
from scorers.judge import score as judge_scorer
from scorers.embedding_scorer import score as embedding_scorer


# RAG项目业务模块
from app.rag_agent import RAGAgent
from app.logger import logger

# ========== 评分器映射字典 ==========
# 大白话：名字对应打分函数，以后加新评分器只在这里加一行
SCORER_MAP = {
    "keyword": keyword_scorer,    #关键词匹配
    "judge": judge_scorer,        # LLM评委
    "embedding": embedding_scorer #向量相似度 
}


def run_eval(case_file: str, output_file: str = "results.jsonl", scorer_type: str = None):
    """
    运行一次完整评测
    case_file：测试集YAML文件路径
    output_file：结果输出文件路径，jsonl格式
    """
    # 1. 加载所有测试用例
    # load_cases()用来加载用例
    cases = load_cases(case_file)
    # 计算一共多少个用例
    total = len(cases)

    # 2. 初始化被测RAG智能体
    logger.info("初始化被测Agent...")
    agent = RAGAgent()

    # 统计变量初始化
    pass_count = 0    #题数计数器
    total_time = 0    #总耗时计数器
    accuracy = 0.0    #准确率
    avg_latency = 0.0 #平均耗时
    results = []      #详细结果列表


    #创建追踪管理对象，负责存所有trace
    trace_manager = TraceManager()
    run_id = trace_manager.new_run()
    logger.info(f"本次测评run_id：{run_id}")

    logger.info(f"开始评测，共 {total} 条用例")
    print("=" * 60)

    # 3. 遍历每一道题执行评测
    for i, case in enumerate(cases):
        question = case["input"]
        case_id = case["id"]
        current_scorer = scorer_type if scorer_type else case.get("scorer", "keyword")
        #每题一个独立会话；用例里写了 thread_group 就按它分组（专测多轮追问）
        thread_id = case.get("thread_group") or f"eval_{case.get('id', i)}"

        # 记录当前步骤序号，每道题从1开始
        current_step = 1
        start = time.time()
        # 调用Agent获取回答，同时拿到Agent内部真实发生的工具调用事件
        chat_result = agent.chat_with_trace(question, thread_id=thread_id)
        answer = chat_result["answer"]
        latency = time.time() - start
        total_time += latency

        # 记录Agent内部实际发生的检索步骤；没有调用工具时不会伪造检索Trace
        for tool_event in chat_result["tool_events"]:
            trace_manager.record_step(
                run_id=run_id,
                case_id=case_id,
                step=current_step,
                kind="tool",
                name=tool_event["name"],
                input_text=tool_event["input_text"],
                output_text=tool_event["output_text"],
                tool_ok=tool_event["tool_ok"],
                latency=tool_event["latency"],
                error=tool_event["error"],
            )
            current_step += 1

        # 记录大模型最终生成步骤
        trace_manager.record_step(
            run_id=run_id,
            case_id=case_id,
            step=current_step,
            kind="llm",
            name="deepseek-chat",
            input_text=question,
            output_text=answer,
            latency=latency,
            error=None
        )

        # 4. 调用对应评分器打分
        scorer_func = SCORER_MAP.get(current_scorer)
        if not scorer_func:
            logger.warning(f"未知评分器：{current_scorer}，跳过")
            continue
        
        score_result = scorer_func(case, answer)
        passed = bool(score_result.get("pass", False))
        score_val = score_result.get("score", 0)
        reason = score_result.get("reason", "")

        # 5. 组装单条结果
        result = {
            "id": case["id"],
            "question": question,
            "answer": answer,
            "pass": passed, # 通过/没通过
            "score": score_val, #评分
            "reason": reason,
            "latency": round(latency, 2), #总用时
            "tags": case.get("tags", [])  #分类标签
        }
        results.append(result)

        # 统计通过数
        if passed:
            pass_count += 1

        # 打印进度
        status = "✅" if passed else "❌"
        print(f"[{i+1}/{total}] {status} {case['id']} | 耗时{latency:.2f}s | {reason}")

    # 6. 计算整体指标
    if total == 0:
        logger.error(f"测试集为空：{case_file}")
    else:
        accuracy = pass_count / total * 100
        avg_latency = total_time / total

    #打包成 metrics 字典
    metrics = {
        "total": total,
        "pass": pass_count,
        "accuracy": round(accuracy, 1),
        "avg_latency": round(avg_latency, 2)
    }

    # 打印汇总结果
    print("\n" + "=" * 60)
    print("📊 评测结果汇总")
    print(f"总用例数：{total}")
    print(f"通过数：{pass_count}")
    print(f"准确率：{accuracy:.1f}%")
    print(f"平均耗时：{avg_latency:.2f}s")
    print("=" * 60)

    # 7. 保存结果到jsonl文件
    with open(output_file, "w", encoding="utf-8") as f:
        for res in results:
            f.write(json.dumps(res, ensure_ascii=False) + "\n")
    
    logger.info(f"评测完成，结果已保存到 {output_file}")

    trace_manager.close()

    # 返回汇总数据
    return {
        "total": total,
        "pass_count": pass_count,
        "accuracy": accuracy,
        "avg_latency": avg_latency,
        "run_id": run_id
    }


# 程序入口
if __name__ == "__main__":
    # 创建参数解析器对象，description是描述，运行--help会显示
    # argparse.ArgumentParser()创建一个命令行参数解析器
    parser = argparse.ArgumentParser(description="Agent评测运行器")

    #添加参数：测试集文件路径
    # cases是参数名，default是默认值，help是帮助说明
    parser.add_argument(
        "--cases",
        default="cases/rag_base.yaml",
        help="测试集YAML文件路径"
    )

    #添加参数：输出结果文件
    parser.add_argument(
        "--output",
        default="results.jsonl",
        help="结果输出文件路径"
    )

    # 添加参数：评分器类型
    parser.add_argument(
        "--scorer", 
        default="keyword", 
        choices=["keyword", "judge", "embedding"],
        help="使用的评分器类型"
    )

    #解析命令行传进来的参数，把所有参数整理好，确认所有参数都无误
    # parse_args()解析命令行输入的参数返回一个带所有参数的对象
    args = parser.parse_args()

    #调用评测函数，传入参数
    run_eval(
        case_file=args.cases,
        scorer_type=args.scorer,
        output_file=args.output
    )
