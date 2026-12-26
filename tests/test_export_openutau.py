"""Tests for the MusicXML to OpenUtau score bridge."""
import unittest

from export_openutau import build_score, select_phonemizer


def sample():
    extracted = {
        "source": "sample.musicxml",
        "part": {"number": 1, "name": "Voz 1"},
        "tempo": {"bpm": 90},
        "meter": {
            "numerator": 2, "denominator": 4,
            "quarter_beats_per_measure": 2,
        },
        "clip": {"first_measure": 2, "last_measure": 2},
        "events": [
            {"midi": 60, "duration_beats": 1, "measure": 2, "tie": None},
            {"midi": 62, "duration_beats": 0.5, "measure": 2, "tie": None},
            {"midi": 64, "duration_beats": 0.5, "measure": 2, "tie": None},
            {"midi": None, "duration_beats": 1, "measure": 2, "tie": None},
        ],
    }
    prepared = {
        "language": "en", "lyric_number": 2,
        "recognition": {"audit_unavailable_syllables": 2},
        "syllables": [
            {
                "event_index": 0, "text": "Sing", "components": ["Sing"],
                "lyric_fragments": [], "note_events": [0],
                "pitch_events": [{"event_index": 0}],
                "recognition": {"status": "unavailable"},
            },
            {
                "event_index": 1, "text": "ing", "components": ["ing"],
                "lyric_fragments": [], "note_events": [1, 2],
                "pitch_events": [{"event_index": 1}, {"event_index": 2}],
                "recognition": {"status": "unavailable"},
            },
        ],
    }
    return extracted, prepared


class ExportOpenUtauTests(unittest.TestCase):
    def test_builds_notes_melisma_and_rest_with_measure_leadin(self):
        extracted, prepared = sample()
        score, report = build_score(
            extracted, prepared, "Singers/Chiaki", "EnglishPhonemizer"
        )
        self.assertEqual(score["start"], 960)
        self.assertEqual(score["time_signature"], [2, 4])
        self.assertEqual(score["notes"], [
            {"lyric": "Sing", "tone": 60, "duration": 480},
            {"lyric": "ing", "tone": 62, "duration": 240},
            {"lyric": "+", "tone": 64, "duration": 240},
            {"rest": 480},
        ])
        self.assertEqual(report["render_note_count"], 4)

    def test_merges_tied_same_pitch_continuation_without_new_attack(self):
        extracted, prepared = sample()
        extracted["events"] = [
            {"midi": 60, "duration_beats": 1, "measure": 2, "tie": "start"},
            {"midi": 60, "duration_beats": 1, "measure": 2, "tie": "stop"},
        ]
        prepared["syllables"] = [{
            "event_index": 0, "text": "Ah", "components": ["Ah"],
            "lyric_fragments": [], "note_events": [0, 1],
            "pitch_events": [{"event_index": 0}, {"event_index": 1}],
            "recognition": {"status": "unavailable"},
        }]
        score, _ = build_score(
            extracted, prepared, "Singers/Chiaki", "EnglishPhonemizer"
        )
        self.assertEqual(score["notes"], [
            {"lyric": "Ah", "tone": 60, "duration": 960}
        ])

    def test_exports_complete_word_on_first_syllable_and_plus_on_following_notes(self):
        extracted, prepared = sample()
        prepared["words"] = [{
            "text": "Singing", "event_indices": [0, 1], "complete": True,
            "segmentation_source": "musicxml_syllabic",
        }]
        score, report = build_score(
            extracted, prepared, "Singers/Chiaki", "EnglishPhonemizer"
        )
        self.assertEqual(score["notes"], [
            {"lyric": "Singing", "tone": 60, "duration": 480},
            {"lyric": "+", "tone": 62, "duration": 240},
            {"lyric": "+", "tone": 64, "duration": 240},
            {"rest": 480},
        ])
        self.assertEqual(report["lyric_rendering"], "musicxml_word_groups")
        self.assertEqual(report["word_group_count"], 1)

    def test_single_unverified_musicxml_token_is_not_treated_as_a_word_group(self):
        extracted, prepared = sample()
        prepared["words"] = [{
            "text": "Singing", "event_indices": [0, 1], "complete": True,
            "segmentation_source": "musicxml_single_unverified",
        }]
        score, report = build_score(
            extracted, prepared, "Singers/Chiaki", "EnglishPhonemizer"
        )
        self.assertEqual(score["notes"][0]["lyric"], "Sing")
        self.assertEqual(score["notes"][1]["lyric"], "ing")
        self.assertEqual(report["word_group_count"], 0)
        self.assertEqual(report["unverified_word_tokens"], 1)

    def test_incomplete_word_falls_back_to_score_syllables(self):
        extracted, prepared = sample()
        prepared["words"] = [{
            "text": "inging", "event_indices": [0, 1], "complete": False,
        }]
        score, report = build_score(
            extracted, prepared, "Singers/Chiaki", "EnglishPhonemizer"
        )
        self.assertEqual(score["notes"][0]["lyric"], "Sing")
        self.assertEqual(score["notes"][1]["lyric"], "ing")
        self.assertEqual(report["unverified_word_tokens"], 1)
        self.assertTrue(any("lack confirmed word boundaries" in item for item in report["warnings"]))

    def test_refuses_multi_component_elision_by_default(self):
        extracted, prepared = sample()
        prepared["syllables"][0]["lyric_fragments"] = [
            {"text": "tre", "syllabic": "end", "separator_before": None},
            {"text": "al", "syllabic": "begin", "separator_before": "elision"},
        ]
        with self.assertRaisesRegex(ValueError, "Elision"):
            build_score(extracted, prepared, "Singers/Chiaki", "CatalanPhonemizer")

    def test_refuses_space_separated_words_sharing_one_note_event(self):
        extracted, prepared = sample()
        prepared["syllables"][0]["lyric_fragments"] = [
            {"text": "foo", "syllabic": "single", "separator_before": None},
            {"text": "bar", "syllabic": "single", "separator_before": "space"},
        ]
        with self.assertRaisesRegex(ValueError, "space-separated lyric fragments"):
            build_score(extracted, prepared, "Singers/Chiaki", "EnglishPhonemizer")

    def test_explicit_elision_experiment_is_marked_in_report(self):
        extracted, prepared = sample()
        prepared["syllables"][0]["lyric_fragments"] = [
            {"text": "tre", "syllabic": "end", "separator_before": None},
            {"text": "al", "syllabic": "begin", "separator_before": "elision"},
        ]
        score, report = build_score(
            extracted, prepared, "Singers/Chiaki", "CatalanPhonemizer",
            allow_unverified_elisions=True,
        )
        self.assertEqual(score["notes"][0]["lyric"], "treal")
        self.assertEqual(report["elision_policy"], "experimental_merge")
        self.assertTrue(report["warnings"])

    def test_word_group_cannot_bypass_elision_guard(self):
        extracted, prepared = sample()
        prepared["syllables"][0]["lyric_fragments"] = [
            {"text": "tre", "syllabic": "end", "separator_before": None},
            {"text": "al", "syllabic": "begin", "separator_before": "elision"},
        ]
        prepared["words"] = [{
            "text": "altre", "event_indices": [0, 1], "complete": True,
            "segmentation_source": "musicxml_syllabic",
        }]
        with self.assertRaisesRegex(ValueError, "Elision"):
            build_score(extracted, prepared, "Singers/Chiaki", "CatalanPhonemizer")
        score, report = build_score(
            extracted, prepared, "Singers/Chiaki", "CatalanPhonemizer",
            allow_unverified_elisions=True,
        )
        self.assertEqual(score["notes"][0]["lyric"], "treal")
        self.assertEqual(score["notes"][1]["lyric"], "ing")
        self.assertEqual(report["word_group_count"], 0)
        self.assertEqual(report["word_groups"], [])

    def test_selects_language_specific_phonemizer(self):
        payload = {"phonemizers": [
            {"id": "OpenUtau.Core.DiffSinger.DiffSingerEnglishPhonemizer",
             "name": "DiffSinger English", "language": "en"},
            {"id": "Extra.CatalanPhonemizer", "name": "Catalan",
             "language": "ca"},
        ]}
        self.assertEqual(
            select_phonemizer(payload, "ca"), "Extra.CatalanPhonemizer"
        )
        self.assertEqual(
            select_phonemizer(payload, "en"),
            "OpenUtau.Core.DiffSinger.DiffSingerEnglishPhonemizer",
        )

    def test_prefers_exact_english_over_english_plus(self):
        payload = {"phonemizers": [
            {"id": "English", "name": "DiffSinger English", "tag": "English", "language": "DiffSinger"},
            {"id": "EnglishPlus", "name": "DiffSinger English+ Phonemizer", "tag": "English+", "language": "DiffSinger"},
        ]}
        self.assertEqual(select_phonemizer(payload, "en"), "English")

    def test_refuses_ambiguous_language_phonemizers(self):
        payload = {"phonemizers": [
            {"id": "CatalanA", "name": "Catalan", "language": "ca"},
            {"id": "CatalanB", "name": "Catalan Alt", "language": "ca"},
        ]}
        with self.assertRaisesRegex(ValueError, "More than one"):
            select_phonemizer(payload, "ca")


if __name__ == "__main__":
    unittest.main()
