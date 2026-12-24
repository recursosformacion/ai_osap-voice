"""Tests for word-context phoneme distribution across syllable notes."""
import unittest

from apply_phoneme_hints import apply_phoneme_hints, split_phonemes_by_syllable


class PhonemeHintTests(unittest.TestCase):
    def test_splits_english_leading_into_orthographic_syllables(self):
        result = split_phonemes_by_syllable(
            ["en/l", "en/iy", "en/d", "en/ih", "en/ng"], "en", 2
        )
        self.assertEqual(result, [
            ["en/l", "en/iy"],
            ["en/d", "en/ih", "en/ng"],
        ])

    def test_splits_english_incense_with_intervocalic_cluster(self):
        result = split_phonemes_by_syllable(
            ["en/ih", "en/n", "en/s", "en/eh", "en/n", "en/s"], "en", 2
        )
        self.assertEqual(result, [
            ["en/ih", "en/n"],
            ["en/s", "en/eh", "en/n", "en/s"],
        ])

    def test_splits_catalan_recer(self):
        result = split_phonemes_by_syllable(
            ["ca/rr", "ca/e", "ca/s", "ca/e", "ca/r"], "ca", 2
        )
        self.assertEqual(result, [
            ["ca/rr", "ca/e"],
            ["ca/s", "ca/e", "ca/r"],
        ])

    def test_refuses_mismatched_vowel_nuclei(self):
        self.assertIsNone(
            split_phonemes_by_syllable(["en/l", "en/iy", "en/d"], "en", 2)
        )

    def test_applies_word_phonemes_to_syllable_notes(self):
        word_score = {
            "start": 960, "bpm": 90,
            "notes": [
                {"lyric": "Leading", "tone": 69, "duration": 240},
                {"lyric": "+", "tone": 71, "duration": 240},
            ],
        }
        syllable_score = {
            "start": 960, "bpm": 90,
            "notes": [
                {"lyric": "Lead", "tone": 69, "duration": 240},
                {"lyric": "ing", "tone": 71, "duration": 240},
            ],
        }
        report = {
            "word_groups": [{
                "text": "Leading", "event_indices": [0, 1],
                "note_indices": [0, 1], "syllables": ["Lead", "ing"],
            }]
        }
        phonemize = {
            "errors": [],
            "parts": [{
                "notes": [{
                    "index": 0, "lyric": "Leading", "tick": 960,
                    "phonemes": [0, 1, 2, 3, 4],
                }],
                "phonemes": [
                    {"phoneme": "en/l"}, {"phoneme": "en/iy"},
                    {"phoneme": "en/d"}, {"phoneme": "en/ih"},
                    {"phoneme": "en/ng"},
                ],
            }],
        }
        output, result = apply_phoneme_hints(
            word_score, report, phonemize, syllable_score, "en"
        )
        self.assertEqual(output["notes"][0]["lyric"], "Lead[en/l en/iy]")
        self.assertEqual(output["notes"][1]["lyric"], "ing[en/d en/ih en/ng]")
        self.assertEqual(result["applied_word_count"], 1)
        self.assertEqual(result["skipped_word_count"], 0)


if __name__ == "__main__":
    unittest.main()
