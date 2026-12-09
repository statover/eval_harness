import os
import sys
import tempfile
import unittest
from unittest import mock

import badcase
from scorers import judge, keyword
from trace import TraceManager

RAG_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "knowledg_base_rag"))
if RAG_ROOT not in sys.path:
    sys.path.insert(0, RAG_ROOT)

from app.utils import validate_file_size


class ScorerRegressionTests(unittest.TestCase):
    def test_keyword_requires_half_of_expected_keywords(self):
        case = {"expected": ["持久化", "内存", "自动保存"]}
        answer = "知识库暂无对比信息，但 FAISS 支持持久化。"

        result = keyword.score(case, answer)

        self.assertFalse(result["pass"])
        self.assertEqual(result["score"], 0.33)

    def test_keyword_allows_two_of_four_core_keywords(self):
        case = {"expected": ["语义", "上下文", "切断", "连贯"]}
        answer = "重叠可以避免切断句子，并保留上下文。"

        result = keyword.score(case, answer)

        self.assertTrue(result["pass"])
        self.assertEqual(result["score"], 0.5)

    def test_judge_returns_actual_model_score(self):
        class FakeChain:
            def invoke(self, _):
                return 0.5

        case = {"expected": ["存储向量", "相似度检索"]}
        with mock.patch.object(judge, "build_judge_chain", return_value=FakeChain()):
            result = judge.score(case, "回答只包含一半必要信息")

        self.assertFalse(result["pass"])
        self.assertEqual(result["score"], 0.5)


class BadcaseRegressionTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.trace = TraceManager(os.path.join(self.temp_dir.name, "trace.db"))

    def tearDown(self):
        self.trace.close()
        self.temp_dir.cleanup()

    def test_in_doc_case_without_tool_call_is_no_retrieval(self):
        self.trace.record_step(
            run_id="run-no-tool",
            case_id="q001",
            step=1,
            kind="llm",
            name="deepseek-chat",
            input_text="测试问题",
            output_text="模型没有调用检索工具",
        )

        category = badcase.classify_badcase(
            "run-no-tool",
            {"id": "q001", "tags": ["in_doc"]},
            "错误回答",
            self.trace,
        )

        self.assertEqual(category, "no_retrieval")

    def test_empty_retrieval_is_retrieval_miss(self):
        self.trace.record_step(
            run_id="run-miss",
            case_id="q001",
            step=1,
            kind="tool",
            name="search_knowledge",
            input_text="测试问题",
            output_text="知识库中没有找到相关内容",
        )

        category = badcase.classify_badcase(
            "run-miss",
            {"id": "q001", "tags": ["in_doc"]},
            "错误回答",
            self.trace,
        )

        self.assertEqual(category, "retrieval_miss")

    def test_successful_retrieval_with_wrong_answer_is_hallucination(self):
        self.trace.record_step(
            run_id="run-content",
            case_id="q001",
            step=1,
            kind="tool",
            name="search_knowledge",
            input_text="测试问题",
            output_text="检索到了足够长的知识库原文内容",
        )

        category = badcase.classify_badcase(
            "run-content",
            {"id": "q001", "tags": ["in_doc"]},
            "与原文不符的回答",
            self.trace,
        )

        self.assertEqual(category, "hallucination")


class FileValidationRegressionTests(unittest.TestCase):
    def test_business_layer_rejects_oversize_file(self):
        oversize_file = os.path.join(
            RAG_ROOT, "test_cases", "files", "oversize_file.txt"
        )

        with self.assertRaisesRegex(ValueError, "最大支持10MB"):
            validate_file_size(oversize_file)


if __name__ == "__main__":
    unittest.main()
