"""End-to-end generation of the real-score review corpus."""
from pathlib import Path
import tempfile
import unittest
import json

from generate_g2p_corpus import generate

SAMPLE = Path(__file__).resolve().parents[1] / "12 canço de la verge.musicxml"


@unittest.skipUnless(SAMPLE.exists(), "sample MusicXML is not present")
class GenerateCorpusTests(unittest.TestCase):
    def test_generates_four_extracts_and_review_file(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            corpus = generate(SAMPLE, out)
            self.assertTrue(corpus["records"])
            self.assertEqual(len(list(out.glob("*.json"))), 9)
            self.assertEqual(json.loads((out / "g2p-review.json").read_text(
                encoding="utf-8")), corpus)
            for part in (1, 2):
                for lang in ("ca", "en"):
                    self.assertTrue((out / f"voz{part}-{lang}-lyrics.json").exists())
            self.assertEqual({r["language"] for r in corpus["records"]}, {"ca", "en"})


if __name__ == "__main__":
    unittest.main()
