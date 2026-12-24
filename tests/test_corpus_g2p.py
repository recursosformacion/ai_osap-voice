"""Tests for score-grounded G2P corpus generation."""
import unittest

from corpus_g2p import build_corpus


class G2PCorpusTests(unittest.TestCase):
    def test_builds_word_records_with_score_context_and_pending_review(self):
        corpus = build_corpus([{
            "source": "sample.musicxml",
            "language": "ca",
            "lyric_number": 3,
            "part": {"number": 1, "name": "Voz 1"},
            "words": [{
                "id": "w0001", "text": "cantada",
                "syllable_ids": ["s00001", "s00002"],
                "event_indices": [3, 4], "measure_numbers": [2, 3],
                "segmentation_source": "musicxml_syllabic",
            }],
            "syllables": [
                {"id": "s00001", "text": "can", "components": ["can"],
                 "is_elision": False, "measure": 2, "event_index": 3},
                {"id": "s00002", "text": "ta‿da", "components": ["ta", "da"],
                 "is_elision": True, "measure": 3, "event_index": 4,
                 "phonemes": None},
            ],
        }])
        record = corpus["records"][0]
        self.assertEqual(record["text"], "cantada")
        self.assertEqual(record["lyric_number"], 3)
        self.assertEqual(record["measure_numbers"], [2, 3])
        self.assertEqual(record["event_indices"], [3, 4])
        self.assertTrue(record["syllables"][1]["is_elision"])
        self.assertIsNone(record["candidate_ipa"])
        self.assertEqual(record["review_status"], "pending")
        self.assertEqual(record["alignment_status"], "pending")
        self.assertEqual(record["segmentation_source"], "musicxml_syllabic")
        self.assertTrue(record["lexical_review_required"])

    def test_preserves_multiple_occurrences_instead_of_deduplicating_context(self):
        doc = {
            "language": "en", "part": {"name": "Voz 2"},
            "words": [{"text": "light", "syllable_ids": ["s1"]}],
            "syllables": [{"id": "s1", "text": "light"}],
        }
        corpus = build_corpus([doc, doc])
        self.assertEqual(len(corpus["records"]), 2)
        self.assertEqual([r["text"] for r in corpus["records"]], ["light", "light"])


if __name__ == "__main__":
    unittest.main()
