import unittest
from evaluate_g2p_ca import evaluate


class EvaluationTests(unittest.TestCase):
    def test_separate_report_and_repeated_words(self):
        corpus = {"records": [
            {"id": "1", "language": "ca", "text": "llum"},
            {"id": "2", "language": "ca", "text": "llum"},
            {"id": "3", "language": "en", "text": "light"},
        ]}
        calls = []
        def transcribe(word):
            calls.append(word)
            return "ʎum"
        report = evaluate(corpus, transcribe, "test")
        self.assertEqual(calls, ["llum"])
        self.assertEqual(len(report["records"]), 2)
        self.assertEqual(report["records"][0]["candidate_ipa"], "ʎum")
        self.assertEqual(report["records"][0]["review_status"], "pending")
        self.assertNotIn("candidate_ipa", corpus["records"][0])

    def test_errors_remain_pending(self):
        def fail(word):
            raise ValueError("unknown")
        report = evaluate({"records": [{"id": "1", "language": "ca", "text": "x"}]}, fail, "test")
        self.assertEqual(report["records"][0]["error"], "unknown")
        self.assertIsNone(report["records"][0]["candidate_ipa"])
