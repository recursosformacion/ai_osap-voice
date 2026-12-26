"""Regression tests for lossless MusicXML lyric fragment extraction."""
import tempfile
import unittest
import zipfile
from pathlib import Path

from musicxml_lyrics import read_part_lyrics

XML = """<?xml version="1.0" encoding="UTF-8"?>
<score-partwise version="4.0">
  <part-list><score-part id="P1"><part-name>Voz 1</part-name></score-part></part-list>
  <part id="P1">
    <measure number="1">
      <attributes><divisions>2</divisions></attributes>
      <note>
        <pitch><step>C</step><octave>4</octave></pitch><duration>2</duration><voice>1</voice>
        <lyric number="1">
          <syllabic>end</syllabic><text>tre</text>
          <elision> </elision><syllabic>begin</syllabic><text>es</text>
          <elision> </elision><syllabic>single</syllabic><text>a</text>
          <end-line/><extend type="start"/>
        </lyric>
        <lyric number="2"><syllabic>single</syllabic><text>three</text></lyric>
      </note>
      <note>
        <pitch><step>D</step><octave>4</octave></pitch><duration>2</duration><voice>1</voice>
        <lyric number="1"><syllabic>single</syllabic><text>foo bar,</text></lyric>
      </note>
    </measure>
  </part>
</score-partwise>
"""

class MusicXmlLyricsTests(unittest.TestCase):
    def write_xml(self, path):
        path.write_text(XML, encoding="utf-8")

    def test_preserves_three_elided_components_and_each_syllabic(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "score.musicxml"
            self.write_xml(path)
            result = read_part_lyrics(path, 1, 1)
        payload = result[(1, 0.0, 1.0, 60)][0]
        self.assertEqual(payload["text"], "tre‿es‿a")
        self.assertTrue(payload["is_elision"])
        self.assertTrue(payload["has_extend"])
        self.assertIn("end-line", payload["lyric_children"])
        self.assertEqual(payload["lyric_markup"][-2]["tag"], "end-line")
        self.assertEqual(payload["lyric_markup"][-1]["attributes"], {"type": "start"})
        self.assertEqual([x["text"] for x in payload["lyric_fragments"]], ["tre", "es", "a"])
        self.assertEqual([x["syllabic"] for x in payload["lyric_fragments"]],
                         ["end", "begin", "single"])
        self.assertEqual([x["separator_before"] for x in payload["lyric_fragments"]],
                         [None, "elision", "elision"])

    def test_plain_space_inside_text_is_a_word_boundary_not_an_elision(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "score.musicxml"
            self.write_xml(path)
            result = read_part_lyrics(path, 1, 1)
        payload = result[(1, 1.0, 1.0, 62)][0]
        self.assertEqual(payload["text"], "foo bar,")
        self.assertFalse(payload["is_elision"])
        self.assertEqual([x["text"] for x in payload["lyric_fragments"]], ["foo", "bar,"])
        self.assertEqual([x["separator_before"] for x in payload["lyric_fragments"]],
                         [None, "space"])
        self.assertEqual(payload["lyric_fragments"][1]["syllabic"], "single")
        self.assertTrue(payload["lyric_fragments"][1]["syllabic_inferred"])

    def test_selects_requested_lyric_number(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "score.musicxml"
            self.write_xml(path)
            result = read_part_lyrics(path, 1, 2)
        self.assertEqual(result[(1, 0.0, 1.0, 60)][0]["text"], "three")
        self.assertNotIn((1, 1.0, 1.0, 62), result)

    def test_reads_mxl_rootfile_from_container(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "score.mxl"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("META-INF/container.xml",
                    '<container><rootfiles><rootfile full-path="scores/main.xml"/>'
                    '</rootfiles></container>')
                archive.writestr("scores/main.xml", XML)
            result = read_part_lyrics(path, 1, 1)
        self.assertEqual(result[(1, 0.0, 1.0, 60)][0]["text"], "tre‿es‿a")

if __name__ == "__main__":
    unittest.main()
