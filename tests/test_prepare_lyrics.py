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

    def test_marks_word_clipped_at_excerpt_start_as_incomplete(self):
        result = prepare(self.source([
            event("ros", "end", start=0, measure=2),
            event("llum", "single", start=1, measure=2),
        ]))
        self.assertFalse(result["words"][0]["complete"])
        self.assertEqual(result["words"][0]["text"], "ros")
        self.assertEqual(
            result["words"][0]["segmentation_source"],
            "musicxml_syllabic_incomplete",
        )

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

    def test_elision_fragments_remain_one_musical_syllable_and_keep_audit(self):
        source_event = event("tre‿es", "end", measure=5)
        source_event["is_elision"] = True
        source_event["lyric_fragments"] = [
            {"text": "tre", "syllabic": "end", "separator_before": None},
            {"text": "es", "syllabic": "begin", "separator_before": "elision"},
        ]
        source_event["lyrics_audit"] = {
            "alignment_mode": "fallback",
            "incidences": [{
                "kind": "fallback_non_synalepha_merge",
                "uncertainty": "high",
                "text": "tre es",
                "detail": "synthetic test",
            }],
        }
        result = prepare(self.source([source_event]))
        self.assertEqual(len(result["syllables"]), 1)
        syllable = result["syllables"][0]
        self.assertEqual(syllable["components"], ["tre", "es"])
        self.assertEqual(syllable["component_syllabic"], ["end", "begin"])
        self.assertTrue(syllable["is_elision"])
        self.assertEqual(syllable["recognition"]["status"], "doubtful")
        self.assertEqual(syllable["recognition"]["alignment_mode"], "fallback")

    def test_elision_keeps_distinct_lexical_words_on_one_note_event(self):
        elided = event("tre‿es", "end", start=1, measure=1)
        elided["is_elision"] = True
        elided["lyric_fragments"] = [
            {"text": "tre", "syllabic": "end", "separator_before": None},
            {"text": "es", "syllabic": "begin", "separator_before": "elision"},
        ]
        result = prepare(self.source([
            event("can", "begin", start=0, measure=1),
            elided,
            event("guard", "end", start=2, measure=1),
        ]))
        self.assertEqual(len(result["syllables"]), 3)
        self.assertEqual([word["text"] for word in result["words"]], ["cantre", "esguard"])
        self.assertEqual(result["words"][0]["syllable_ids"][-1],
                         result["words"][1]["syllable_ids"][0])
        self.assertEqual(result["words"][0]["event_indices"], [0, 1])
        self.assertEqual(result["words"][1]["event_indices"], [1, 2])
        left_component = result["words"][0]["syllable_components"][-1]
        right_component = result["words"][1]["syllable_components"][0]
        self.assertEqual(left_component["text"], "tre")
        self.assertEqual(right_component["text"], "es")
        self.assertEqual(left_component["syllable_id"], right_component["syllable_id"])
        self.assertEqual(left_component["musical_syllable_text"], "tre‿es")
        self.assertTrue(left_component["is_elision"])

    def test_plain_space_ends_a_word_without_creating_an_elision(self):
        source_event = event("foo bar,", "single")
        source_event["lyric_fragments"] = [
            {"text": "foo", "syllabic": "single", "separator_before": None},
            {"text": "bar,", "syllabic": "single", "separator_before": "space",
             "syllabic_inferred": True},
        ]
        result = prepare(self.source([source_event]))
        syllable = result["syllables"][0]
        self.assertFalse(syllable["is_elision"])
        self.assertEqual(syllable["components"], ["foo", "bar,"])
        self.assertEqual([word["text"] for word in result["words"]], ["foo", "bar,"])
        self.assertEqual([word["segmentation_source"] for word in result["words"]],
                         ["musicxml_single_unverified", "musicxml_single_unverified"])
        self.assertEqual(result["words"][0]["event_indices"], [0])
        self.assertEqual(result["words"][1]["event_indices"], [0])

    def test_audit_incidence_on_melisma_measure_marks_previous_syllable(self):
        continuation = event(None, midi=64, start=1, duration=2, measure=2)
        continuation["lyrics_audit"] = {
            "alignment_mode": "fallback",
            "incidences": [{
                "kind": "fallback_non_synalepha_merge",
                "uncertainty": "high",
                "text": "a e",
                "detail": "uncertain continuation measure",
            }],
        }
        result = prepare(self.source([
            event("la", "single", start=0, duration=1, measure=1),
            continuation,
        ]))
        syllable = result["syllables"][0]
        self.assertEqual(syllable["recognition"]["status"], "doubtful")
        self.assertEqual(syllable["recognition"]["alignment_mode"], "fallback")
        self.assertEqual(len(syllable["recognition"]["incidences"]), 1)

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
