#trace追踪模块
#大白话：就是调流水账，用户问了什么、检索到了什么文档、给大模型传了什么提示词、大模型返回了什么

#导入sqlite3，用本地数据库存trace，不用额外装服务
import sqlite3
import time
#导入uuid，生成唯一的run_id，每次评测都不一样
import uuid
#导入日期工具，格式化时间
from datetime import datetime

class TraceManager:
    """
    链路追踪管理器
    作用：统一负责记录所有步骤的trace，存到数据库里，方便后续查询和归因
    """

    def __init__(self, dp_path: str = "eval_trace.db"):
        """
        初始化追踪管理器
        dp_path: 数据文件路径，默认存在当前的目录的eval_trace.db
        """
        #保存数据库路径到实例属性，后面方法都能用
        self.db_path = dp_path
        #连接数据库,connect()属性用来连接数据
        self.conn = sqlite3.connect(dp_path)
        #创建游标，用来执行SQL语句 cursor()游标属性
        self.cursor = self.conn.cursor()
        #初始化表，不存在就自动建
        self._init_table()

    def _init_table(self):
        """
        内部方法：创建traces表
        开头的下划线表示这是内部的方法，外面不用直接调用
        """
        #执行建表SQL，IF NOT EXISTS 保证重复运行不会报错
        self.cursor.execute("""
        CREATE TABLE IF NOT EXISTS traces (
            id INTEGER PRIMARY KEY AUTOINCREMENT,  -- 自增主键，每条记录唯一编号
            run_id TEXT NOT NULL,                  -- 评测批次ID，同一次评测所有记录共享
            case_id TEXT NOT NULL,                 -- 测试用例ID，对应哪道题
            step INTEGER NOT NULL,                 -- 步骤序号，按执行顺序递增
            kind TEXT NOT NULL,                    -- 步骤类型：llm大模型 / tool工具调用
            name TEXT NOT NULL,                    -- 具体名称，比如模型名、工具名
            input_digest TEXT,                     -- 输入摘要，前200字，省空间又能看大概
            output_digest TEXT,                    -- 输出摘要
            tool_ok INTEGER DEFAULT 1,             -- 工具是否成功，1成功0失败，默认成功
            latency_ms INTEGER,                    -- 耗时，单位毫秒，更精确
            error TEXT,                            -- 错误信息，没报错就是空
            ts TEXT DEFAULT CURRENT_TIMESTAMP      -- 时间戳，记录发生时间
        )
        """)
        #提交建表操作，真正生效
        self.conn.commit()

    def new_run(self) -> str:
        """
        生成一个新的评测批次ID
        作用：每跑一次评测，生成一个唯一run_id，把这次所有题目trace归到一起
        返回：生成的run_id字符串
        """

        #uuid4生成随机唯一ID，几乎不可能重复
        run_id = uuid.uuid4().hex
        return run_id

    def record_step(self, run_id: str, case_id: str, step: int, kind: str, name: str,
                    input_text: str = "", output_text: str = "",
                    tool_ok: bool = True, latency: float = 0.0, error: str = None):
        """
        记录一步操作的trace
        这是最核心的方法，每执行一步就调用一次，把信息存进数据库

        参数解释：
        run_id：评测批次ID
        case_id：用例ID
        step：第几步，从1开始数
        kind：步骤类型，llm或者tool
        name：具体名字，比如"deepseek-chat"、"search_konwledge"
        input_text：完整输入内容，方法内部自动截取前200字当摘要
        output_text：完整输出内容，同理
        tool_ok：工具是否调用成功，布尔值
        latency：耗时，单位秒，方法内部自动转成毫秒
        error：错误信息，没有就传None
        """
        input_digest = input_text[:200] if input_text else ""
        output_digest = output_text[:200] if output_text else ""
        latency_ms = int(latency * 1000)
        tool_ok_int = 1 if tool_ok else 0
        #格式化当前时间
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        #执行插入SQL，用占位符？防止SQL注入，更安全
        self.cursor.execute("""
        INSERT INTO traces 
        (run_id, case_id, step, kind, name, input_digest, output_digest, tool_ok, latency_ms, error, ts)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            run_id, case_id, step, kind, name,
            input_digest, output_digest, tool_ok_int, latency_ms, error, ts
        ))
        #提交插入，数据真正存进去
        self.conn.commit()

    def get_case_traces(self, run_id: str, case_id: str) -> list:
        """
        查询某一道题的所有trace步骤
        作用：归因分析的时候，查这道题完整的执行链路
        返回：该题的所有步骤记录列表
        """
        self.cursor.execute("""
        SELECT * FROM traces WHERE run_id = ? AND case_id = ? ORDER BY step ASC
        """, (run_id, case_id))
        rows = self.cursor.fetchall()
        return rows
    def close(self):
        self.conn.close()
        


        