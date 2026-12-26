"""Integration checks against the real choral MusicXML bundled with the repository."""
from pathlib import Path
import unittest

import extract_score
from prepare_lyrics import prepare
from export_openutau import build_score
from corpus_g2p import build_corpus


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

    def test_real_elision_is_not_silently_exported_as_a_word(self):
        extracted = extract_score.extract(
            SAMPLE, part_choice="1", lyric_number=1, bpm=90,
            first_measure=1, measure_count=8, language="ca",
        )
        prepared = prepare(extracted)
        with self.assertRaisesRegex(ValueError, "Elision"):
            build_score(extracted, prepared, "Singers/Chiaki", "CatalanPhonemizer")

    def test_real_elision_experiment_is_explicit_and_traced(self):
        extracted = extract_score.extract(
            SAMPLE, part_choice="1", lyric_number=1, bpm=90,
            first_measure=1, measure_count=8, language="ca",
        )
        score, report = build_score(
            extracted, prepare(extracted), "Singers/Chiaki", "CatalanPhonemizer",
            allow_unverified_elisions=True,
        )
        self.assertEqual(report["elision_policy"], "experimental_merge")
        self.assertTrue(any("Experimental elision" in w for w in report["warnings"]))
        self.assertTrue(score["notes"])

    def test_all_nine_real_elisions_are_preserved_as_single_note_events(self):
        cases = (
            ("1", 1, (1, 5, 11)),
            ("2", 1, (11,)),
            ("1", 3, (17, 34)),
            ("2", 3, (17, 34)),
        )
        total_elisions = 0
        for part_number, lyric_number, measures in cases:
            for measure in measures:
                with self.subTest(part=part_number, lyric=lyric_number, measure=measure):
                    extracted = extract_score.extract(
                        SAMPLE, part_choice=part_number, lyric_number=lyric_number,
                        bpm=90, first_measure=measure, measure_count=1,
                        language="ca",
                    )
                    prepared = prepare(extracted)
                    elisions = [
                        item for item in prepared["syllables"]
                        if item["is_elision"]
                    ]
                    total_elisions += len(elisions)
                    score, report = build_score(
                        extracted, prepared, "Singers/Chiaki", "CatalanPhonemizer",
                        allow_unverified_elisions=True,
                    )
                    self.assertEqual(report["elision_policy"], "experimental_merge")
                    for item in elisions:
                        event_index = item["event_index"]
                        self.assertEqual(
                            sum(1 for entry in report["events"]
                                if entry["event_index"] == event_index
                                and entry["kind"] == "lyric"),
                            1,
                        )
        self.assertEqual(total_elisions, 9)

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

    def test_real_score_builds_review_records_for_all_vocal_texts(self):
        prepared_documents = []
        for part_number, first_measure in (("1", 1), ("2", 11)):
            for language, lyric_number in (("ca", 1), ("en", 2)):
                extracted = extract_score.extract(
                    SAMPLE, part_choice=part_number, lyric_number=lyric_number,
                    bpm=90, first_measure=first_measure, measure_count=8,
                    language=language,
                )
                prepared_documents.append(prepare(extracted))
        corpus = build_corpus(prepared_documents)
        self.assertEqual(len(corpus["records"]), sum(
            len(document["words"]) for document in prepared_documents
        ))
        self.assertEqual(
            {(record["part"], record["language"]) for record in corpus["records"]},
            {("Voz 1", "ca"), ("Voz 1", "en"), ("Voz 2", "ca"), ("Voz 2", "en")},
        )
        self.assertTrue(all(record["review_status"] == "pending"
                            for record in corpus["records"]))
        self.assertTrue(all(record["measure_numbers"] for record in corpus["records"]))


if __name__ == "__main__":
    unittest.main()
