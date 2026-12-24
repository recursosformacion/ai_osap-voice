import unittest
from review_lexical_units import build_units


class LexicalTests(unittest.TestCase):
    def setUp(self):
        self.corpus = {"records": [
            {"id": "1", "language": "ca", "part": "Voz 1", "source": "score",
             "syllables": [{"text": "Ver"}]},
            {"id": "2", "language": "ca", "part": "Voz 1", "source": "score",
             "syllables": [{"text": "ge"}]},
        ]}

    def test_explicit_group_preserves_syllables(self):
        result = build_units(self.corpus, [{"text": "Verge", "record_ids": ["1", "2"]}])
        self.assertEqual(result["units"][0]["text"], "Verge")
        self.assertEqual(len(result["units"][0]["syllables"]), 2)
        self.assertEqual(result["unassigned_record_ids"], [])

    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            build_units(self.corpus, [{"text": "Verge", "record_ids": ["1", "1"]}])

    def test_unassigned_preserved(self):
        self.assertEqual(build_units(self.corpus, [])["unassigned_record_ids"], ["1", "2"])
