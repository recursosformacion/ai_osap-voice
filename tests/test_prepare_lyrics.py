"""Tests for syllable grouping and sustained lyric handling."""
import unittest

from prepare_lyrics import prepare


def event(text=None, syllabic=None, midi=60, start=0, duration=1, tie=None, measure=None):
    return {
        "text": text, "syllabic": syllabic, "midi": midi,
        "start_beats": start, "duration_beats": duration,
        "tie": tie, "measure": measure,
    }


class PrepareLyricsTests(unittest.TestCase):
    def source(self, events):
        return {
            "source": "synthetic.musicxml",
            "part": {"number": 1, "name": "Voz 1"},
            "text": {"language": "ca", "lyric_number": 1},
            "events": events, "duration_beats": len(events),
            "duration_seconds": 4.0,
        }

    def test_groups_begin_middle_end_as_one_word_with_location(self):
        result = prepare(self.source([
            event("can", "begin", start=0, measure=2),
            event("ta", "middle", start=1, measure=2),
            event("da", "end", start=2, measure=3),
            event("llum", "single", start=3, measure=3),
        ]))
        self.assertEqual([word["text"] for word in result["words"]], ["cantada", "llum"])
        self.assertEqual(len(result["words"][0]["syllable_ids"]), 3)
        self.assertEqual(result["words"][0]["event_indices"], [0, 1, 2])
        self.assertEqual(result["words"][0]["measure_numbers"], [2, 3])
        self.assertEqual(result["syllables"][2]["measure"], 3)
        self.assertTrue(all(word["complete"] for word in result["words"]))
        self.assertEqual(result["words"][0]["segmentation_source"], "musicxml_syllabic")
        self.assertEqual(result["words"][1]["segmentation_source"], "musicxml_single_unverified")

    def test_marks_interrupted_musicxml_word_as_incomplete(self):
        result = prepare(self.source([
            event("can", "begin"), event("llum", "single"),
        ]))
        self.assertFalse(result["words"][0]["complete"])
        self.assertEqual(result["words"][0]["segmentation_source"], "musicxml_syllabic_incomplete")

    def test_preserves_elision_as_components(self):
        result = prepare(self.source([event("tre‿al", "single")]))
        syllable = result["syllables"][0]
        self.assertTrue(syllable["is_elision"])
        self.assertEqual(syllable["components"], ["tre", "al"])
        self.assertEqual(result["words"][0]["text"], "tre‿al")

    def test_attaches_ties_and_melisma_to_previous_syllable(self):
        result = prepare(self.source([
            event("la", "single", midi=60, start=0, duration=1, tie="start"),
            event(None, midi=60, start=1, duration=1, tie="stop"),
            event(None, midi=64, start=2, duration=2),
            event(None, midi=None, start=4, duration=1),
            event("llum", "single", midi=62, start=5, duration=1),
        ]))
        first = result["syllables"][0]
        self.assertEqual(first["duration_beats"], 4.0)
        self.assertEqual(first["note_events"], [0, 1, 2])
        self.assertEqual([item["kind"] for item in first["continuations"]], ["tie", "melisma"])
        self.assertEqual(result["syllables"][1]["text"], "llum")

    def test_manual_ipa_override_is_used_without_guessing(self):
        result = prepare(self.source([event("llum", "single")]),
                         {"ca": {"llum": {"phonemes": "ʎum"}}})
        self.assertEqual(result["syllables"][0]["phonemes"], "ʎum")
        self.assertEqual(result["syllables"][0]["phoneme_source"], "manual_override")
        self.assertEqual(result["phonemization"]["status"], "complete")

    def test_known_catalan_niu_pronunciation_can_override_g2p_candidate(self):
        result = prepare(self.source([event("niu", "single")]),
                         {"ca": {"niu": {"phonemes": "ˈniw"}}})
        self.assertEqual(result["syllables"][0]["phonemes"], "ˈniw")
        self.assertEqual(result["syllables"][0]["phoneme_source"], "manual_override")

    def test_some_but_not_all_manual_overrides_are_partial(self):
        result = prepare(self.source([
            event("llum", "single", start=0), event("cel", "single", start=1),
        ]), {"ca": {"llum": {"phonemes": "ʎum"}}})
        self.assertEqual(result["phonemization"]["status"], "partial")

    def test_missing_language_is_rejected(self):
        data = self.source([event("hola", "single")])
        data["text"]["language"] = None
        with self.assertRaisesRegex(ValueError, "no language"):
            prepare(data)


if __name__ == "__main__":
    unittest.main()
