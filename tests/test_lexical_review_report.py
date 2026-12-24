import unittest

from lexical_review_report import build_review_report


class LexicalReviewReportTests(unittest.TestCase):
    def test_adds_context_only_within_same_stream_and_never_guesses_words(self):
        corpus = {"records": [
            {"id": "a", "language": "ca", "part": "Voz 1", "source": "score",
             "text": "Ver", "measure_numbers": [1], "event_indices": [0],
             "segmentation_source": "musicxml_single_unverified",
             "complete": True,
             "syllables": [{"text": "Ver", "components": ["Ver"]}]},
            {"id": "b", "language": "ca", "part": "Voz 1", "source": "score",
             "text": "ge", "measure_numbers": [1], "event_indices": [1],
             "segmentation_source": "musicxml_syllabic_incomplete", "complete": False,
             "syllables": [{"text": "ge", "components": ["ge"]}]},
            {"id": "c", "language": "ca", "part": "Voz 2", "source": "score",
             "text": "al", "measure_numbers": [11], "event_indices": [0],
             "segmentation_source": "musicxml_single_unverified",
             "syllables": [{"text": "al", "components": ["al"]}]},
        ]}
        result = build_review_report(corpus)
        first, second, third = result["records"]
        self.assertEqual(first["context_after"]["record_id"], "b")
        self.assertIsNone(first["context_before"])
        self.assertIsNone(third["context_before"])
        self.assertIsNone(first["reviewed_lexical_text"])
        self.assertIn("word_boundary_not_confirmed", first["review_flags"])
        self.assertEqual(first["review_priority"], "normal")
        self.assertEqual(second["review_priority"], "high")
        self.assertFalse(second["complete"])

    def test_context_does_not_cross_between_lyric_numbers(self):
        corpus = {"records": [
            {"id": "one", "language": "ca", "part": "Voz 1", "source": "score",
             "lyric_number": 1, "text": "Ver", "syllables": []},
            {"id": "three", "language": "ca", "part": "Voz 1", "source": "score",
             "lyric_number": 3, "text": "La", "syllables": []},
        ]}
        result = build_review_report(corpus)["records"]
        self.assertIsNone(result[0]["context_after"])
        self.assertIsNone(result[1]["context_before"])
        self.assertEqual([item["lyric_number"] for item in result], [1, 3])

    def test_flags_elision_components_without_splitting_them(self):
        corpus = {"records": [{
            "id": "x", "language": "ca", "part": "Voz 1", "source": "score",
            "text": "que‿ens", "segmentation_source": "musicxml_single_unverified",
            "syllables": [{"text": "que‿ens", "components": ["que", "ens"],
                           "is_elision": True}],
        }]}
        item = build_review_report(corpus)["records"][0]
        self.assertEqual(item["syllables"][0]["components"], ["que", "ens"])
        self.assertIn("contains_elision_components", item["review_flags"])
        self.assertIn("one_musical_syllable_has_multiple_components", item["review_flags"])


if __name__ == "__main__":
    unittest.main()
