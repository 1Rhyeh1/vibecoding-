"""RAG pipeline tests: parsing, chunking, retrieval and traceable citations."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.rag import answerer, pipeline, retriever  # noqa: E402


class RagTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pipeline.ensure_index()

    def test_five_papers_loaded(self):
        self.assertEqual(len(pipeline.get_papers()), 5)

    def test_pdf_pages_present(self):
        for paper in pipeline.get_papers():
            self.assertGreater(paper["page_count"], 0, paper["id"])

    def test_chunks_have_provenance(self):
        chunks = pipeline.get_chunks()
        self.assertGreater(len(chunks), 100)
        for chunk in chunks[:200]:
            self.assertTrue(chunk["chunk_id"])
            self.assertTrue(chunk["paper_id"])
            self.assertGreaterEqual(chunk["page"], 1)
            self.assertTrue(chunk["text"].strip())

    def test_retrieval_returns_scored_chunks(self):
        results = retriever.search(pipeline.get_index(), "3D indoor scene generation language layout")
        self.assertGreater(len(results), 0)
        scores = [item["score"] for item in results]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertTrue(all(not item["is_reference"] for item in results))

    def test_answer_has_traceable_citation(self):
        result = answerer.answer("What is the core method of LayoutGPT?", ["layoutgpt"])
        self.assertEqual(result["status"], "answered")
        self.assertGreaterEqual(len(result["citations"]), 1)

        chunks = {chunk["chunk_id"]: chunk for chunk in pipeline.get_chunks()}
        for citation in result["citations"]:
            chunk = chunks[citation["chunk_id"]]
            self.assertEqual(chunk["page"], citation["page"])
            self.assertEqual(chunk["paper_id"], citation["paper_id"])
            probe = citation["quote"][:40]
            self.assertIn(probe, chunk["text"])

    def test_unrelated_question_has_no_evidence(self):
        result = answerer.answer("buddhist meditation ritual in ancient temples", ["layoutgpt"])
        self.assertEqual(result["status"], "no_evidence")

    def test_tables_are_downweighted_not_dominant(self):
        results = retriever.search(pipeline.get_index(), "scene layout metric table", top_k=6)
        self.assertTrue(results)
        self.assertTrue(any(not item["is_table"] for item in results))


if __name__ == "__main__":
    unittest.main()