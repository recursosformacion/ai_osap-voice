"""End-to-end generation of the real-score review corpus."""
from pathlib import Path
import tempfile
import unittest
import json

from generate_g2p_corpus import generate

SAMPLE = Path(__file__).resolve().parents[1] / "12 canço de la verge.musicxml"


@unittest.skipUnless(SAMPLE.exists(), "sample MusicXML is not present")
class GenerateCorpusTests(unittest.TestCase):
    def test_generates_full_score_for_all_four_lyric_numbers(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            corpus = generate(SAMPLE, out)
            self.assertTrue(corpus["records"])
            self.assertEqual(len(list(out.glob("*.json"))), 18)
            self.assertEqual(json.loads((out / "g2p-review.json").read_text(
                encoding="utf-8")), corpus)
            for part in (1, 2):
                for lang, lyric_number in (("ca", 1), ("en", 2), ("ca", 3), ("en", 4)):
                    name = f"voz{part}-{lang}-l{lyric_number}"
                    self.assertTrue((out / f"{name}.json").exists())
                    self.assertTrue((out / f"{name}-lyrics.json").exists())
            self.assertTrue((out / "lexical-review-queue.json").exists())
            self.assertEqual({r["language"] for r in corpus["records"]}, {"ca", "en"})
            self.assertEqual({r["lyric_number"] for r in corpus["records"]}, {1, 2, 3, 4})
            self.assertTrue(all(r["measure_numbers"] for r in corpus["records"]))

    def test_generator_applies_manual_catalan_override(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            generate(SAMPLE, out)
            prepared = json.loads((out / "voz2-ca-l1-lyrics.json").read_text(encoding="utf-8"))
            niu = [item for item in prepared["syllables"] if item["text"].casefold() == "niu"]
            self.assertTrue(niu, "the sample score should contain the Catalan syllable 'niu'")
            self.assertEqual(niu[0]["phonemes"], "ˈniw")
            self.assertEqual(niu[0]["phoneme_source"], "manual_override")


if __name__ == "__main__":
    unittest.main()
