import unittest
from review_lexical_units import build_units


class LexicalTests(unittest.TestCase):
    def setUp(self):
        self.corpus = {"records": [
            {"id": "1", "language": "ca", "part": "Voz 1", "source": "score",
             "syllables": [{"text": "Ver"}]},
            {"id": "2", "language": "ca", "part": "Voz 1", "source": "score",
             "syllables": [{"text": "ge"}]},
            {"id": "3", "language": "ca", "part": "Voz 1", "source": "score",
             "syllables": [{"text": "de"}]},
            {"id": "4", "language": "ca", "part": "Voz 2", "source": "score",
             "syllables": [{"text": "al"}]},
        ]}

    def test_explicit_group_preserves_syllables(self):
        result = build_units(self.corpus, [{"text": "Verge", "record_ids": ["1", "2"]}])
        self.assertEqual(result["units"][0]["text"], "Verge")
        self.assertEqual(len(result["units"][0]["syllables"]), 2)
        self.assertEqual(result["unassigned_record_ids"], ["3", "4"])

    def test_duplicate_rejected(self):
        with self.assertRaisesRegex(ValueError, "repeated"):
            build_units(self.corpus, [{"text": "Verge", "record_ids": ["1", "1"]}])

    def test_unassigned_preserved(self):
        self.assertEqual(
            build_units(self.corpus, [])["unassigned_record_ids"],
            ["1", "2", "3", "4"],
        )

    def test_nonconsecutive_records_rejected(self):
        with self.assertRaisesRegex(ValueError, "consecutive"):
            build_units(self.corpus, [{"text": "Verde", "record_ids": ["1", "3"]}])

    def test_reversed_records_rejected(self):
        with self.assertRaisesRegex(ValueError, "score-corpus order"):
            build_units(self.corpus, [{"text": "Verge", "record_ids": ["2", "1"]}])

    def test_cross_part_group_rejected(self):
        with self.assertRaisesRegex(ValueError, "one language, part and source"):
            build_units(self.corpus, [{"text": "Verge", "record_ids": ["2", "4"]}])

    def test_group_cannot_cross_lyric_numbers(self):
        corpus = {"records": [
            {"id": "a", "language": "ca", "part": "Voz 1", "source": "score",
             "lyric_number": 1, "syllables": [{"text": "Ver"}]},
            {"id": "b", "language": "ca", "part": "Voz 1", "source": "score",
             "lyric_number": 3, "syllables": [{"text": "La"}]},
        ]}
        with self.assertRaisesRegex(ValueError, "lyric number"):
            build_units(corpus, [{"text": "Verla", "record_ids": ["a", "b"]}])

    def test_empty_lexical_unit_rejected(self):
        corpus = {"records": [
            {"id": "1", "language": "ca", "part": "Voz 1", "source": "score",
             "syllables": []},
        ]}
        with self.assertRaisesRegex(ValueError, "at least one score syllable"):
            build_units(corpus, [{"text": "x", "record_ids": ["1"]}])


if __name__ == "__main__":
    unittest.main()
