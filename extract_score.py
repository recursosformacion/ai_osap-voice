"""Extract a vocal part from MusicXML into a timed JSON score."""
import argparse
import json
from pathlib import Path
from music21 import converter, note, chord, tempo


def extract(path, part_number=1, verse=1, bpm=None):
    score = converter.parse(str(path))
    parts = list(score.parts)
    if not 1 <= part_number <= len(parts):
        raise ValueError(f"Part must be between 1 and {len(parts)}")
    part = parts[part_number - 1]
    if bpm is None:
        marks = list(score.recurse().getElementsByClass(tempo.MetronomeMark))
        if not marks:
            raise ValueError("No tempo in score; specify --bpm")
        bpm = marks[0].getQuarterBPM()
    if bpm <= 0:
        raise ValueError("BPM must be positive")
    events = []
    flat = part.flatten()
    for n in flat.notesAndRests:
        start = float(n.offset)
        duration = float(n.duration.quarterLength)
        if duration == 0:
            continue
        if isinstance(n, chord.Chord):
            raise ValueError("Selected part contains chords; choose a monophonic voice")
        if not isinstance(n, (note.Note, note.Rest)):
            continue
        lyric = next((l for l in n.lyrics if str(l.number) == str(verse)), None)
        events.append({
            "start_beats": start,
            "duration_beats": duration,
            "start_seconds": start * 60 / bpm,
            "duration_seconds": duration * 60 / bpm,
            "midi": None if n.isRest else n.pitch.midi,
            "text": lyric.text if lyric else None,
            "syllabic": lyric.syllabic if lyric else None,
            "tie": n.tie.type if n.tie else None,
        })
    return {"part": part_number, "name": part.partName, "verse": verse,
            "bpm": bpm, "events": events}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--part", type=int, default=1)
    parser.add_argument("--verse", type=int, default=1)
    parser.add_argument("--bpm", type=float)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = extract(args.input, args.part, args.verse, args.bpm)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
