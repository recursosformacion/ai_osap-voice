"""Read a vocal staff from MusicXML/MXL and produce a beat-accurate event timeline."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from music21 import chord, converter, meter, note, tempo

PROFILES_FILE = Path(__file__).with_name("score_profiles.json")


def _first_time_signature(score: Any, part: Any) -> meter.TimeSignature:
    for stream in (part, score):
        signatures = list(stream.recurse().getElementsByClass(meter.TimeSignature))
        if signatures:
            return signatures[0]
    raise ValueError("The MusicXML does not declare a time signature.")


def _resolve_part(parts: list[Any], part_choice: str) -> tuple[int, Any]:
    if part_choice.isdigit():
        index = int(part_choice)
        if 1 <= index <= len(parts):
            return index, parts[index - 1]
        raise ValueError(f"Part number {index} is outside 1..{len(parts)}")
    matches = [(i, p) for i, p in enumerate(parts, 1)
               if (p.partName or "").casefold() == part_choice.casefold()]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise ValueError(f"More than one part is named {part_choice!r}; select its number.")
    raise ValueError(
        f"No part named {part_choice!r}. Available parts: "
        + ", ".join(f"{i}: {p.partName or 'Unnamed'}" for i, p in enumerate(parts, 1))
    )


def _read_score_tempo(score: Any) -> float | None:
    marks = list(score.flatten().getElementsByClass(tempo.MetronomeMark))
    values = []
    for mark in marks:
        value = mark.getQuarterBPM()
        if value and value > 0 and value not in values:
            values.append(float(value))
    if len(values) > 1:
        raise ValueError(
            "The score contains tempo changes. Supply --bpm to set one constant rehearsal tempo."
        )
    return values[0] if values else None


def _profile(path: Path) -> dict[str, Any]:
    if not PROFILES_FILE.exists():
        return {}
    profiles = json.loads(PROFILES_FILE.read_text(encoding="utf-8"))
    return profiles.get(path.name, {})


def list_parts(path: Path) -> list[dict[str, Any]]:
    score = converter.parse(str(path))
    return [{"number": i, "name": part.partName or f"Part {i}"}
            for i, part in enumerate(score.parts, 1)]


def extract(path: Path, part_choice: str = "1", lyric_number: int = 1,
            bpm: float | None = None, first_measure: int | None = None,
            measure_count: int | None = None, language: str | None = None) -> dict[str, Any]:
    score = converter.parse(str(path))
    parts = list(score.parts)
    if not parts:
        raise ValueError("No parts were found in the MusicXML.")
    part_number, part = _resolve_part(parts, part_choice)
    ts = _first_time_signature(score, part)
    score_bpm = _read_score_tempo(score)
    effective_bpm = float(bpm if bpm is not None else score_bpm or 0)
    if effective_bpm <= 0:
        raise ValueError("No tempo is marked in the score; set --bpm.")

    selected = part
    if first_measure is not None or measure_count is not None:
        start = first_measure or 1
        if start < 1 or (measure_count is not None and measure_count < 1):
            raise ValueError("Measure numbers and measure count must be positive.")
        end = start + measure_count - 1 if measure_count is not None else 999999
        selected = part.measures(start, end)

    events = []
    for element in selected.flatten().notesAndRests:
        start_beats = float(element.offset)
        duration_beats = float(element.duration.quarterLength)
        if duration_beats <= 0:
            continue
        if isinstance(element, chord.Chord):
            raise ValueError(
                f"Part {part_number} contains a chord at beat {start_beats}; "
                "select a monophonic vocal part."
            )
        if not isinstance(element, (note.Note, note.Rest)):
            continue
        lyric = next(
            (item for item in element.lyrics
             if str(item.number or 1) == str(lyric_number)),
            None,
        )
        events.append({
            "start_beats": start_beats,
            "duration_beats": duration_beats,
            "start_seconds": start_beats * 60.0 / effective_bpm,
            "duration_seconds": duration_beats * 60.0 / effective_bpm,
            "midi": None if element.isRest else int(element.pitch.midi),
            "text": lyric.text if lyric else None,
            "syllabic": lyric.syllabic if lyric else None,
            "tie": element.tie.type if element.tie else None,
            "measure": getattr(element, "measureNumber", None),
        })

    if not events:
        raise ValueError(f"No notes or rests found in part {part_number}.")
    end_beats = max(e["start_beats"] + e["duration_beats"] for e in events)
    return {
        "source": path.name,
        "part": {"number": part_number, "name": part.partName or f"Part {part_number}"},
        "text": {"language": language, "lyric_number": lyric_number},
        "tempo": {"score_bpm": score_bpm, "bpm": effective_bpm,
                  "overridden": bpm is not None},
        "meter": {"numerator": ts.numerator, "denominator": ts.denominator,
                  "display": f"{ts.numerator}/{ts.denominator}",
                  "quarter_beats_per_measure": float(ts.barDuration.quarterLength)},
        "duration_beats": end_beats,
        "duration_seconds": end_beats * 60.0 / effective_bpm,
        "events": events,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="MusicXML or compressed MXL file")
    parser.add_argument("--list-parts", "--list-voices", dest="list_parts",
                        action="store_true", help="list score parts and exit")
    parser.add_argument("--part", "--voice", default="1",
                        help="part of the score to sing, by number or exact name")
    parser.add_argument("--language", choices=("ca", "en"),
                        help="language/text version, using the score profile mapping")
    parser.add_argument("--lyric-number", type=int,
                        help="explicit MusicXML lyric number (overrides --language)")
    parser.add_argument("--verse", type=int,
                        help="legacy alias for --lyric-number")
    parser.add_argument("--bpm", type=float, help="override tempo; meter is read from score")
    parser.add_argument("--from-measure", type=int)
    parser.add_argument("--measures", type=int)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    if args.list_parts:
        print(json.dumps(list_parts(args.input), ensure_ascii=False, indent=2))
        return
    if args.out is None:
        parser.error("--out is required unless --list-parts is used")
    if args.lyric_number is not None and args.verse is not None:
        parser.error("Use only one of --lyric-number or --verse")

    profile = _profile(args.input)
    language_map = profile.get("languages", {})
    if args.lyric_number is not None:
        lyric_number, language = args.lyric_number, None
    elif args.verse is not None:
        lyric_number, language = args.verse, None
    elif args.language:
        if args.language not in language_map:
            parser.error(
                f"No mapping for language {args.language!r} in {PROFILES_FILE.name}; "
                "use --lyric-number instead."
            )
        lyric_number, language = int(language_map[args.language]["lyric_number"]), args.language
    else:
        lyric_number = int(profile.get("default_lyric_number", 1))
        language = profile.get("default_language")

    result = extract(args.input, args.part, lyric_number, args.bpm,
                     args.from_measure, args.measures, language)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Extracted {len(result['events'])} events from {result['part']['name']}")
    print(f"Text: {language or 'lyric number ' + str(lyric_number)}")
    print(f"Meter: {result['meter']['display']} (read from score)")
    print(f"Tempo: {result['tempo']['bpm']:g} BPM")
    print(f"Duration: {result['duration_seconds']:.2f} s")
    print(f"Written: {args.out}")


if __name__ == "__main__":
    main()
