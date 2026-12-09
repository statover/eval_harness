#自动生成报告-Markdown报告
import json
from datetime import datetime

def load_results(file_path: str) -> list:
    """
    加载jsonl格式的评测结果文件
    file_path：结果文件路径
    返回：所有结果组成的列表
    """

    results = []
    #以只读模式打开文件，指定utf-8编码
    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            #json.loads 把JSON字符串转为Python字典
            results.append(json.loads(line))
    return results

def calculate_metrics(results: list) -> dict:
    """
    计算所有评测指标
    results：所有测评结果列表
    返回：包含各项指标的字典
    """
    total = len(results)
    # 统计通过的数量：遍历所有结果，pass为True就计数
    pass_count = sum(1 for r in results if r["pass"])
    # 准确率
    accuracy = pass_count / total * 100 if total > 0 else 0

    #计算平均耗时：把所有结果的latency加起来，除以总数
    total_latency = sum(r["latency"] for r in results)
    avg_latency = total_latency / total if total > 0 else 0

    #计算平均得分
    total_score = sum(r["score"] for r in results)
    avg_score = total_score / total if total > 0 else 0

    #按标签分类统计准确率
    #先收集所有出现过的标签
    
    #先创建一个空集合
    all_tags = set()
    for r in results:
        for tag in r["tags"]:
            all_tags.add(tag)

    #逐个标签统计准确率
    tag_accuracy = {}
    for tag in all_tags:
        #筛选出带这个标签的题目
        tag_cases = [r for r in results if tag in r["tags"]]
        #统计这个标签下通过的题数
        tag_pass = sum( 1 for r in tag_cases if r["pass"])
        #计算或者标签的准确率
        tag_ass = tag_pass / len(tag_cases) * 100 if tag_cases else 0
        #存进字典，保留1位小数
        tag_accuracy[tag] = round(tag_ass, 1)

    #收集所有错题的题目，单独出来，方便归因
    failed_cases = [r for r in results if not r["pass"]]

    return {
        "total": total,                      #总测试题数量
        "pass_count": pass_count,            #通过的数量
        "accuracy": round(accuracy, 1),      #准确率保留一位小数
        "avg_latency": round(avg_latency, 1),#平均耗时
        "avg_score": round(avg_score, 3),    #计算平均得分
        "tag_accuracy": tag_accuracy,        #每个标签的准确率
        "failed_cases": failed_cases         #所有的错题
    }

def generate_markdown(metrics: dict, scorer_name: str, result_file: str) -> str:
    """
    把统计指标拼成Markdown格式的报告字符串
    metrics: 计算好的指标字典
    scorer_name: 用的哪个评分器
    result_file: 对应的结果文件名
    返回：完整的Markdown报告文本
    """
    #获取当前时间，作为报告生成时间
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    #用f-string拼接报告内容，三引号可以写多行字符串
    report = f"""# RAG系统评测报告
- 生成时间：{now}
- 评分器：{scorer_name}
-结果文件：{result_file}

## 核心指标
| 指标 | 数值 |
| -----| -----|
| 总用例数 | {metrics['total']} |
| 通过数 | {metrics['pass_count']} |
| 准确率 | {metrics['accuracy']}% |
| 平均得分 | {metrics['avg_score']} |
| 平均耗时 | {metrics['avg_latency']}s |

## 分类准确率（按标签）
| 标签 | 准确率 |
|------|--------|
"""
    #遍历标签准确率，逐行拼进表格
    for tag, acc in metrics["tag_accuracy"].items():
        report += f"| {tag} | {acc}% |\n"

    # 加错题列表
    report += f"""
#错题详情
共 {len(metrics['failed_cases'])} 道未通过
"""
    #遍历每道错题，拼出题号、问题、原因
    for i, case in enumerate(metrics["failed_cases"]):
        report += f"""
### {i+1}.{case['id']}
- 问题：{case['question']}
- 得分：{case['score']}
- 原因：{case["reason"]}
- AI回答：{case['answer'][:100]}...
"""
    return report

def save_report(report_text: str, output_file: str):
    """
    把报告内容保存成Markdown文件
    report_text: 报告字符串
    output_file: 输出的md文件路径
    """
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(report_text)
    print(f"评测报告已保存道：{output_file}")

def main(result_file: str, scorer_name: str, output_file: str):
    """主函数：加载结果 -> 计算指标 -> 生成报告 -> 保存文件"""
    # 1. 加载结果
    results = load_results(result_file)
    # 2. 计算指标
    metrics = calculate_metrics(results)
    # 3. 生成报告
    report = generate_markdown(metrics, scorer_name, result_file)
    # 4. 保存文件
    save_report(report, output_file)

#程序入口：直接运行这个文件就能生成报告
if __name__ == "__main__":
    main(
        result_file="results_embedding.jsonl",
        scorer_name="向量相似度评分器",
        output_file="report_embedding.md"
    )
