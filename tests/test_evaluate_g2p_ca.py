import unittest
from evaluate_g2p_ca import evaluate, evaluate_lexical_units


class EvaluationTests(unittest.TestCase):
    def test_separate_report_and_repeated_words(self):
        corpus = {"records": [
            {"id": "1", "language": "ca", "text": "llum", "lyric_number": 3,
             "measure_numbers": [2], "syllables": [{
                 "text": "al", "musical_syllable_text": "tre‿al",
                 "is_elision": True, "component_index": 1,
                 "component_count": 2, "measure": 2, "event_index": 4,
             }]},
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
        self.assertEqual(report["records"][0]["lyric_number"], 3)
        self.assertEqual(report["records"][0]["syllables"][0]["text"], "al")
        self.assertEqual(
            report["records"][0]["syllables"][0]["musical_syllable_text"], "tre‿al"
        )
        self.assertEqual(report["evaluation_unit"], "score_token")
        self.assertNotIn("candidate_ipa", corpus["records"][0])

    def test_errors_remain_pending(self):
        def fail(word):
            raise ValueError("unknown")
        report = evaluate({"records": [{"id": "1", "language": "ca", "text": "x"}]}, fail, "test")
        self.assertEqual(report["records"][0]["error"], "unknown")
        self.assertIsNone(report["records"][0]["candidate_ipa"])

    def test_lexical_evaluation_uses_reviewed_spelling_and_keeps_syllables(self):
        corpus = {"records": [{
            "id": "g2p-00001", "language": "ca", "text": "Ver",
            "source": "score.musicxml", "part": "Voz 1",
            "syllables": [{
                "text": "Ver", "components": ["Ver"], "manual_ipa": None,
                "measure": 1, "event_index": 0,
            }],
        }, {
            "id": "g2p-00002", "language": "ca", "text": "ge",
            "source": "score.musicxml", "part": "Voz 1",
            "syllables": [{
                "text": "ge", "components": ["ge"], "manual_ipa": None,
                "measure": 1, "event_index": 1,
            }],
        }]}
        calls = []
        def transcribe(word):
            calls.append(word)
            return "ˈvɛɾʒə"
        report = evaluate_lexical_units(
            corpus, [{"text": "Verge", "record_ids": ["g2p-00001", "g2p-00002"]}],
            transcribe, "test",
        )
        self.assertEqual(calls, ["Verge"])
        self.assertEqual(report["evaluation_unit"], "reviewed_lexical_word")
        record = report["records"][0]
        self.assertEqual(record["text"], "Verge")
        self.assertEqual(record["record_ids"], ["g2p-00001", "g2p-00002"])
        self.assertEqual(record["candidate_ipa"], "ˈvɛɾʒə")
        self.assertEqual([s["text"] for s in record["syllables"]], ["Ver", "ge"])
        self.assertEqual(record["alignment_status"], "pending")
        self.assertEqual(record["review_status"], "pending")


if __name__ == "__main__":
    unittest.main()
