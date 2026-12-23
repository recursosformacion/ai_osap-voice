"""Integration checks against the real choral MusicXML bundled with the repository."""
from pathlib import Path
import unittest

import extract_score
from prepare_lyrics import prepare


SAMPLE = Path(__file__).resolve().parents[1] / "12 canço de la verge.musicxml"


@unittest.skipUnless(SAMPLE.exists(), "sample MusicXML is not present")
class SampleScoreTests(unittest.TestCase):
    def test_sample_parts_and_meter(self):
        parts = extract_score.list_parts(SAMPLE)
        self.assertEqual(
            [part["name"] for part in parts],
            ["Voz 1", "Voz 2", "Teclado (MD)", "Teclado (MI)"],
        )

    def test_catalan_elision_is_preserved_in_lyric_preparation(self):
        extracted = extract_score.extract(
            SAMPLE, part_choice="1", lyric_number=1, bpm=90,
            first_measure=1, measure_count=8, language="ca",
        )
        prepared = prepare(extracted)
        elisions = [syllable for syllable in prepared["syllables"]
                    if syllable["is_elision"]]
        self.assertTrue(elisions)
        self.assertTrue(any("tre" in item["components"] for item in elisions))
        self.assertEqual(prepared["phonemization"]["status"], "pending")

    def test_both_languages_extract_for_both_vocal_parts(self):
        for part_number, first_measure in (("1", 1), ("2", 11)):
            for language, lyric_number in (("ca", 1), ("en", 2)):
                with self.subTest(part=part_number, language=language):
                    result = extract_score.extract(
                        SAMPLE,
                        part_choice=part_number,
                        lyric_number=lyric_number,
                        bpm=90,
                        first_measure=first_measure,
                        measure_count=8,
                        language=language,
                    )
                    self.assertEqual(result["meter"]["display"], "2/4")
                    self.assertEqual(result["clip"]["first_measure"], first_measure)
                    self.assertEqual(result["clip"]["last_measure"], first_measure + 7)
                    self.assertEqual(
                        result["clip"]["score_start_beats"],
                        (first_measure - 1) * 2.0,
                    )
                    self.assertAlmostEqual(result["duration_beats"], 16.0)
                    self.assertTrue(any(event["text"] for event in result["events"]))
                    self.assertTrue(
                        all(event["lyric_number"] in (None, lyric_number)
                            for event in result["events"])
                    )
                    self.assertTrue(
                        all(first_measure <= event["measure"] <= first_measure + 7
                            for event in result["events"])
                    )


if __name__ == "__main__":
    unittest.main()
