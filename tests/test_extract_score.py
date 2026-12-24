"""Regression tests for MusicXML extraction and excerpt timing."""
from pathlib import Path
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from music21 import meter, note, stream

import extract_score


class ExtractScoreTests(unittest.TestCase):
    def test_explicit_lyric_number_keeps_language_for_preparation(self):
        profile = {
            "default_language": "ca", "default_lyric_number": 1,
            "languages": {
                "ca": {"lyric_number": 1},
                "en": {"lyric_number": 2},
            },
            "available_lyric_numbers": {"ca": [1, 3], "en": [2, 4]},
        }
        args = SimpleNamespace(lyric_number=3, verse=None, language="ca")
        self.assertEqual(extract_score.resolve_lyric_selection(args, profile), (3, "ca"))

    def test_language_default_selects_primary_text(self):
        profile = {
            "default_language": "ca", "default_lyric_number": 1,
            "languages": {"ca": {"lyric_number": 1}},
            "available_lyric_numbers": {"ca": [1, 3]},
        }
        args = SimpleNamespace(lyric_number=None, verse=None, language="ca")
        self.assertEqual(extract_score.resolve_lyric_selection(args, profile), (1, "ca"))

    def test_rejects_lyric_number_registered_for_another_language(self):
        profile = {
            "languages": {"ca": {"lyric_number": 1}},
            "available_lyric_numbers": {"ca": [1, 3]},
        }
        args = SimpleNamespace(lyric_number=4, verse=None, language="ca")
        with self.assertRaisesRegex(ValueError, "not registered"):
            extract_score.resolve_lyric_selection(args, profile)

    def make_score(self):
        score = stream.Score()
        part = stream.Part()
        part.partName = "Voz 1"

        first = stream.Measure(number=1)
        first.insert(0, meter.TimeSignature("2/4"))
        first.insert(0, note.Note("C4", quarterLength=1))
        first.insert(1, note.Rest(quarterLength=1))

        second = stream.Measure(number=2)
        second.insert(0, note.Note("D4", quarterLength=2))

        part.append(first)
        part.append(second)
        score.insert(0, part)
        return score

    def test_excerpt_starts_at_zero_but_keeps_score_position(self):
        score = self.make_score()
        with patch.object(extract_score.converter, "parse", return_value=score):
            result = extract_score.extract(
                Path("synthetic.musicxml"),
                part_choice="1",
                bpm=90,
                first_measure=2,
                measure_count=1,
            )

        self.assertEqual(result["clip"]["score_start_beats"], 2.0)
        self.assertEqual(result["duration_beats"], 2.0)
        self.assertEqual(result["events"][0]["start_beats"], 0.0)
        self.assertEqual(result["events"][0]["score_start_beats"], 2.0)
        self.assertEqual(result["events"][0]["start_seconds"], 0.0)
        self.assertAlmostEqual(result["duration_seconds"], 4.0 / 3.0)

    def test_full_score_keeps_final_measure_duration(self):
        score = self.make_score()
        with patch.object(extract_score.converter, "parse", return_value=score):
            result = extract_score.extract(
                Path("synthetic.musicxml"), part_choice="1", bpm=90
            )

        self.assertEqual(result["duration_beats"], 4.0)
        second_note = next(event for event in result["events"] if event["midi"] == 62)
        self.assertEqual(second_note["start_beats"], 2.0)

    def test_rejects_measure_range_beyond_score(self):
        score = self.make_score()
        with patch.object(extract_score.converter, "parse", return_value=score):
            with self.assertRaisesRegex(ValueError, "part ends at measure 2"):
                extract_score.extract(
                    Path("synthetic.musicxml"),
                    part_choice="1",
                    bpm=90,
                    first_measure=2,
                    measure_count=2,
                )

    def test_rejects_language_without_matching_lyrics(self):
        score = self.make_score()
        with patch.object(extract_score.converter, "parse", return_value=score):
            with self.assertRaisesRegex(ValueError, "No lyrics were found for language"):
                extract_score.extract(
                    Path("synthetic.musicxml"),
                    part_choice="1",
                    bpm=90,
                    language="en",
                    lyric_number=2,
                )

    def test_attaches_matching_measure_from_external_omr_audit(self):
        score = self.make_score()
        audit = {"summary": {"lyrics_audit": {
            "totals": {"high_uncertainty_count": 1},
            "by_part": [{
                "part_index": 1,
                "part_name": "Voz 1",
                "measures": [{
                    "measure": 1, "verse": 1, "alignment_mode": "fallback",
                    "incidences": [{
                        "kind": "fallback_non_synalepha_merge",
                        "uncertainty": "high", "text": "a e", "detail": "test",
                    }],
                }],
            }],
        }}}
        with patch.object(extract_score.converter, "parse", return_value=score):
            result = extract_score.extract(
                Path("synthetic.musicxml"), part_choice="1", bpm=90,
                lyrics_audit=audit,
            )
        first_note = next(item for item in result["events"] if item["midi"] == 60)
        self.assertEqual(first_note["lyrics_audit"]["alignment_mode"], "fallback")
        self.assertEqual(result["lyrics_audit"]["totals"]["high_uncertainty_count"], 1)

    def test_rejects_non_positive_tempo(self):
        score = self.make_score()
        with patch.object(extract_score.converter, "parse", return_value=score):
            with self.assertRaisesRegex(ValueError, "positive BPM"):
                extract_score.extract(
                    Path("synthetic.musicxml"), part_choice="1", bpm=0
                )


if __name__ == "__main__":
    unittest.main()
