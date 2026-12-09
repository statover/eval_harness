#badcase自动归因分类

import json
from case_loader import load_cases
from trace import TraceManager

def classify_badcase(run_id: str, case: dict, answer: str, trace_manager: TraceManager) -> str:
    """
    自动判断错题的原因，返回归因分类
    参数：
    run_id：评测批次ID
    case：单条测试用例
    answer：模型的回答
    trace_manager：追踪管理器对象，用来查trace
    返回：分类字符串，四类之一 + other
    """
    #拿到这道题所有trace步骤
    traces = trace_manager.get_case_traces(run_id, case["id"])
    if not traces:
        return "other"

    #判断1--有没有超时
    #阈值：单步超过5秒就算超时，可调整
    timeout_threshold = 5000
    for t in traces:
        latency_ms = t[9]
        if latency_ms and latency_ms > timeout_threshold:
            return "timeout"

    #判断2--是不是文档内的题，但是没调用检索
    #先判断这道题是不是应该要检索的（in_doc标签）
    tags = case.get("tags", [])
    need_retrieval = "in_doc" in tags

    if need_retrieval:
        has_tool_call = any(t[4] == "tool" for t in traces)
        if not has_tool_call:
            return "no_retrieval"

    #判断3--调用了检索，但是没搜到内容
    #找到检索工具的那步trace，看输出是否明确表示未命中或检索失败
        for t in traces:
            if t[4] == "tool" and t[5] == "search_knowledge":
                output_digest = (t[7] or "").strip()
                if (
                    not output_digest
                    or "知识库中没有找到相关内容" in output_digest
                    or "检索出错" in output_digest
                    or "查询内容不能为空" in output_digest
                ):
                    return "retrieval_miss"

    #判断4--检索到了，但回答和资料不符，属于幻觉
    #简单判断：应该检索且检索到了内容，但还是答错了，大概率是大模型没按资料来
    if need_retrieval:
        has_tool_call = any(t[4] == "tool" for t in traces)
        has_content = False
        for t in traces:
            if t[4] == "tool" and t[5] == "search_knowledge":
                if t[7] and len(t[7].strip()) >= 10:
                    has_content = True
                    break
        if has_tool_call and has_content:
            return "hallucination"
    return "other"

def run_classify(run_id: str, results_file: str, case_file: str):
    """批量给所有错题做归因"""
    tm = TraceManager()
    cases = load_cases(case_file)
    #转成字典，方便按id查
    case_map = {c["id"]: c for c in cases}

    #加载评测结果
    results = []
    with open(results_file, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                results.append(json.loads(line))

    print("=" * 60)
    print("Badcase 归因统计")
    print("=" * 60)

    stats = {
        "timeout": 0,
        "no_retrieval": 0,
        "retrieval_miss": 0,
        "hallucination": 0,
        "other": 0
    }

    #遍历所有错题
    failed = [r for r in results if not r["pass"]]
    for r in failed:
        case_id = r["id"]
        case = case_map.get(case_id)
        if not case:
            continue

        #调用归因函数
        category = classify_badcase(run_id, case, r["answer"], tm)
        stats[category] += 1

        print(f"- {case_id}：{category} | {r['reason']}")

    print("\n📊 归因统计：")
    for k, v in stats.items():
        print(f"  {k}: {v} 道")

    tm.close()
    return stats

        

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Badcase 自动归因")
    parser.add_argument(
        "--run-id",
        required=True,
        help="评测批次ID（runner.py 打印的 run_id）",
    )
    parser.add_argument(
        "--results",
        default="results.jsonl",
        help="评测结果 jsonl 文件路径",
    )
    parser.add_argument(
        "--cases",
        default="cases/rag_base.yaml",
        help="测试集 YAML 文件路径",
    )
    args = parser.parse_args()

    run_classify(
        run_id=args.run_id,
        results_file=args.results,
        case_file=args.cases,
    )
