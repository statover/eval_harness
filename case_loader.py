import sys
import os

# 计算RAG项目的绝对路径
rag_project_path = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "knowledg_base_rag")
)

# 路径校验
if not os.path.exists(rag_project_path):
    raise FileNotFoundError(
        f"找不到RAG项目：{rag_project_path}\n请检查文件夹名称和路径是否正确"
    )

# 加入Python搜索路径，优先级最高
sys.path.insert(0, rag_project_path)

# 导入yaml解析库，用来读取YAML格式的测试集文件
import yaml
# 导入日志工具
from app.logger import logger


def load_cases(file_path: str) -> list:
    """
    加载YAML格式的测试用例集
    file_path：YAML文件路径
    返回：测试用例列表，每个元素是一个字典
    """
    try:
        # 以只读模式打开YAML文件，指定utf-8防止中文乱码
        with open(file_path, "r", encoding="utf-8") as f:
            # safe_load 安全加载，把YAML文本转成Python列表/字典
            cases = yaml.safe_load(f)
        
        logger.info(f"加载测试集成功，共 {len(cases)} 条用例，文件：{file_path}")
        return cases
    
    except Exception as e:
        logger.error(f"加载测试集失败：{str(e)}", exc_info=True)
        raise
