import json
from datetime import datetime

# 加载文件
def load_results(file_path: str) -> list:
    results = []
    with open(file_path, "r",encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            #json.load()把JSON字符串转成Python字典
            results.append(json.loads(line))
    return results

def calc_basic_metrics(result: list) -> dict:
    """
    计算一份结果的基础指标
    results: 评测结果列表
    作用：统一计算逻辑，避免重复代码，保证两次对比用同一套标准
    返回：包含总用例数、通过数、准确率、平均得分、平均耗时的字典
    """
    total = len(result)
    pass_count = sum(1 for r in result if r["pass"])
    #准确率
    accuracy = round(pass_count / total * 100, 1) if total > 0 else 0.0
    #平均得分
    avg_score = round(sum (r["score"] for r in result) / total, 3) if total > 0 else 0.0
    #计算平均耗时
    avg_latency = round(sum(r["latency"] for r in result) / total, 2) if total > 0 else 0.0

    return {
        "total": total,
        "pass_count": pass_count,
        "accuracy": accuracy,
        "avg_score": avg_score,
        "avg_latency": avg_latency
    }

def calc_tag_metrics(results: list) -> dict:
    """
    按标签分组计算准确率
    作用：看不同类型题目的表现变化，精准定位优化效果集中在哪类题上
    返回：{标签名: 准确率} 的字典
    """
    all_tags = set()
    for r in results:
        for tag in r["tags"]:
            all_tags.add(tag)

    tag_acc = {}
    for tag in all_tags:
        #筛选标签下所有题目
        tag_cases = [r for r in results if tag in r["tags"]]
        #统计通过数量
        tag_pass = sum(1 for r in tag_cases if r["pass"])
        #计算标签的准确率
        tag_acc[tag] = round(tag_pass / len(tag_cases) * 100, 1) if tag_cases else 0.0

    return tag_acc

def compare_results(baseline_file: str, new_file: str) -> dict:
    """
    核心对比函数：对比基线版本和新版本的评测结果
    baseline_file: 旧版本结果文件路径（优化前的基准）
    new_file: 新版本结果文件路径（优化后的版本）
    作用：计算所有维度的对比数据，生成完整结构化对比结果
    返回：包含所有对比信息的字典，后面生成报告直接用
    """
    #第一步，加载两份结果
    baseline = load_results(baseline_file)
    new = load_results(new_file)

    #第二步，分别计算两分结果的基础指标
    base_metrics = calc_basic_metrics(baseline)
    new_metrics = calc_basic_metrics(new)

    #第三步：计算基础指标的变化量
    #变化量 = 新值 - 旧值，正数就是提升，负数就是下降
    basic_diff = {
        "pass_count_diff": new_metrics["pass_count"] - base_metrics["pass_count"],
        "accuracy_diff": round(new_metrics["accuracy"] - base_metrics["accuracy"], 1),
        "avg_score_diff": round(new_metrics["avg_score"] - base_metrics["avg_score"], 3),
        "avg_latency_diff": round(new_metrics["avg_latency"] - base_metrics["avg_latency"], 2)
    }

    #计算标签分组的准确率对比
    base_tag = calc_tag_metrics(baseline)
    new_tag = calc_tag_metrics(new)
    # 合并所有标签，取并集，保证两边的标签都能对比到
    all_tags = set(base_tag.keys()) | set(new_tag.keys())
    tag_diff = {}
    for tag in all_tags:
        base_acc = base_tag.get(tag, 0.0)
        new_acc = new_tag.get(tag, 0.0)
        tag_diff[tag] = {
            "baseline": base_acc,
            "new": new_acc,
            "diff": round(new_acc - base_acc, 1)
        }

    #计算错题变化
    # 先把两份结果转成字典
    base_map = {r["id"]: r for r in baseline}
    new_map = {r["id"]: r for r in new}

    improved = [] #装优化题
    degraded = [] #装退化题
    always_fail = [] #装顽固题

    for case_id in base_map.keys():
        base_pass = base_map[case_id]["pass"]
        new_pass = new_map.get(case_id, {}).get("pass", False)

        if not base_pass and new_pass:
            improved.append(case_id)
        elif base_pass and not new_pass:
            degraded.append(case_id)
        elif not base_pass and not new_pass:
            always_fail.append(case_id)


# 第6步：组装所有对比结果，统一返回
    return {
        "baseline_file": baseline_file,
        "new_file": new_file,
        "baseline_metrics": base_metrics,
        "new_metrics": new_metrics,
        "basic_diff": basic_diff,
        "tag_diff": tag_diff,
        "improved": improved,
        "degraded": degraded,
        "always_fail": always_fail
    }
def generate_diff_report(diff_result: dict) -> str:
    """
    把对比结果拼成Markdown格式的报告文本
    diff_result: compare_results返回的结构化对比数据
    作用：把冰冷的数据转成易读的正式报告
    返回：完整的Markdown报告字符串
    """
    now =  datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    report = f"""
- 生成时间：{now}
- 基线版本（优化前）：{diff_result['baseline_file']}
- 新版本（优化后）：{diff_result['new_file']}
## 一、核心指标对比
| 指标 | 基线版本 | 新版本 | 变化量 |
|------|----------|--------|--------|
| 总用例数 | {diff_result['baseline_metrics']['total']} | {diff_result['new_metrics']['total']} | - |
| 通过数 | {diff_result['baseline_metrics']['pass_count']} | {diff_result['new_metrics']['pass_count']} | {diff_result['basic_diff']['pass_count_diff']:+d} |
| 准确率 | {diff_result['baseline_metrics']['accuracy']}% | {diff_result['new_metrics']['accuracy']}% | {diff_result['basic_diff']['accuracy_diff']:+.1f}% |
| 平均得分 | {diff_result['baseline_metrics']['avg_score']} | {diff_result['new_metrics']['avg_score']} | {diff_result['basic_diff']['avg_score_diff']:+.3f} |
| 平均耗时 | {diff_result['baseline_metrics']['avg_latency']}s | {diff_result['new_metrics']['avg_latency']}s | {diff_result['basic_diff']['avg_latency_diff']:+.2f}s |

## 二、分类标签准确率对比
| 标签 | 基线版本 | 新版本 | 变化量 |
|------|----------|--------|--------|
"""
    for tag, data in sorted(diff_result["tag_diff"].items()):
        report += f"| {tag} | {data['baseline']}% | {data['new']}% | {data['diff']:+.1f}% |\n"

    #以下两段必须在循环外部追加，否则每个标签都会重复渲染一遍
    report += f"""
## 三、错题变化分析
- ✅ 优化后做对的题（变好）：{len(diff_result['improved'])} 道
  - 题号：{', '.join(sorted(diff_result['improved'])) if diff_result['improved'] else '无'}
- ❌ 优化后做错的题（变差）：{len(diff_result['degraded'])} 道
  - 题号：{', '.join(sorted(diff_result['degraded'])) if diff_result['degraded'] else '无'}
- ⚠️  两次都做错的题（顽固错题）：{len(diff_result['always_fail'])} 道
  - 题号：{', '.join(sorted(diff_result['always_fail'])) if diff_result['always_fail'] else '无'}

## 四、优化结论
"""
    # 根据准确率变化自动生成简单结论
    acc_diff = diff_result["basic_diff"]["accuracy_diff"]
    if acc_diff > 0:
        report += f"准确率提升 {acc_diff:.1f} 个百分点。"
    elif acc_diff < 0:
        report += f"准确率下降 {abs(acc_diff):.1f} 个百分点。"
    else:
        report += "准确率无变化。"

    # 口径提示：两次评测的评分标准必须一致，否则差值不代表效果变化
    report += (
        "\n\n> ⚠️ 可比性前提：只有两次评测使用同一评分口径（同样的评分器、同样的判对阈值）时，"
        "上面的差值才代表「优化效果」。若其中一次调整过评分口径（例如关键词命中阈值从「命中即算对」"
        "改为「覆盖率≥50% 才算对」），通过率下降属于**回归基线重设**，不等于效果退化，"
        "必须在同口径下重跑一次才能判断优劣。"
    )

    return report

def save_report(report_text: str, output_file: str):
    """
    把报告内容保存成Markdown文件
    report_text: 报告字符串内容
    output_file: 输出的md文件路径
    作用：持久化保存，方便后续查看和归档
    """
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(report_text)
    print(f"✅ 对比报告已保存到：{output_file}")

def main(baseline_file: str, new_file: str, output_file: str):
    """
    主函数：串起整个对比流程
    1. 加载两份结果文件
    2. 计算所有对比数据
    3. 生成Markdown报告
    4. 保存到文件
    """
    diff_result = compare_results(baseline_file, new_file)
    report = generate_diff_report(diff_result)
    save_report(report, output_file)
    
if __name__ == "__main__":
    main(
        baseline_file="results_embedding.jsonl",
        new_file="results_embedding_fixed.jsonl",
        output_file="diff_embedding_v1_vs_v2.md"
    )