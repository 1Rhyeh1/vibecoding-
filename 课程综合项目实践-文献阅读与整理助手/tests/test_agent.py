"""Agent, skills, tools and trace tests."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.agent import executor, guard, router, tracer  # noqa: E402
from app.rag import pipeline  # noqa: E402
from app.skills import compare, skim  # noqa: E402
from app.tools import metadata  # noqa: E402


class AgentTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pipeline.ensure_index()

    def test_intent_qa(self):
        self.assertEqual(router.classify("What dataset is used in DPR?")["intent"], "qa")

    def test_intent_compare(self):
        self.assertEqual(router.classify("对比这两篇论文的方法")["intent"], "compare")

    def test_intent_skim(self):
        self.assertEqual(router.classify("给我一份速读卡")["intent"], "skim")

    def test_intent_metadata(self):
        self.assertEqual(router.classify("PaperQA 的作者和年份")["intent"], "metadata")

    def test_refusal_generate_text(self):
        self.assertIsNotNone(guard.detect_refusal("帮我改写这篇论文的摘要"))

    def test_refusal_online_search(self):
        self.assertIsNotNone(guard.detect_refusal("上网找更多最新论文"))

    def test_refusal_batch_limit(self):
        self.assertIsNotNone(guard.detect_refusal("一次处理 10 篇论文"))

    def test_refusal_translation(self):
        self.assertIsNotNone(guard.detect_refusal("把这篇论文全文翻译成中文"))

    def test_skim_six_fields(self):
        card = skim.build_skim("2312.07559")
        self.assertIn("fields", card)
        self.assertEqual(len(card["fields"]), 6)
        for field in card["fields"]:
            self.assertIn("label", field)
            self.assertIn("found", field)
            if field["found"]:
                self.assertGreaterEqual(field["page"], 1)

    def test_compare_two_papers(self):
        table = compare.build_compare(["2312.07559", "2004.04906"])
        self.assertIn("rows", table)
        self.assertEqual(len(table["rows"]), 2)
        self.assertGreaterEqual(len(table["columns"]), 4)

    def test_compare_rejects_one_paper(self):
        table = compare.build_compare(["2312.07559"])
        self.assertIn("error", table)

    def test_compare_rejects_six_papers(self):
        table = compare.build_compare(["a", "b", "c", "d", "e", "f"])
        self.assertIn("error", table)

    def test_metadata_lookup_by_id(self):
        record = metadata.lookup_one("2310.11511")
        self.assertIsNotNone(record)
        self.assertIn("Self-RAG", record["title"])

    def test_metadata_lookup_by_keyword(self):
        records = metadata.lookup(keyword="PaperQA")
        self.assertTrue(records)
        self.assertEqual(records[0]["id"], "2312.07559")

    def test_agent_qa_trace_saved(self):
        result = executor.handle("What is the main contribution of Self-RAG?", [])
        self.assertEqual(result["intent"], "qa")
        self.assertEqual(result["status"], "answered")
        self.assertTrue(result["trace_id"])

        trace = tracer.load_trace(result["trace_id"])
        self.assertIsNotNone(trace)
        self.assertGreaterEqual(len(trace["steps"]), 3)
        self.assertIn(trace["termination"], {"answer_found", "refused", "error"})

    def test_agent_refusal(self):
        result = executor.handle("帮我改写这篇论文的摘要", [])
        self.assertEqual(result["intent"], "refuse")
        self.assertEqual(result["status"], "refused")

    def test_agent_skim(self):
        result = executor.handle("生成速读卡", ["2312.07559"], action="skim")
        self.assertEqual(result["intent"], "skim")
        self.assertEqual(result["skill"], "literature-skim")
        self.assertIn("fields", result["data"])

    def test_agent_compare(self):
        result = executor.handle("对比选中的论文", ["2312.07559", "2004.04906"], action="compare")
        self.assertEqual(result["intent"], "compare")
        self.assertEqual(result["skill"], "literature-compare")
        self.assertEqual(len(result["data"]["rows"]), 2)

    def test_agent_metadata(self):
        result = executor.handle("PaperQA 的作者和年份", [], action="metadata")
        self.assertEqual(result["intent"], "metadata")
        self.assertEqual(result["skill"], "metadata-lookup")
        self.assertEqual(result["data"]["id"], "2312.07559")


if __name__ == "__main__":
    unittest.main()