"""Read a vocal staff from MusicXML/MXL and produce a beat-accurate event timeline."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

from musicxml_lyrics import read_part_lyrics

from music21 import chord, converter, meter, note, stream, tempo

PROFILES_FILE = Path(__file__).with_name("score_profiles.json")


def _first_time_signature(score: Any, part: Any) -> meter.TimeSignature:
    for source in (part, score):
        signatures = list(source.recurse().getElementsByClass(meter.TimeSignature))
        if signatures:
            unique = {(item.numerator, item.denominator) for item in signatures}
            if len(unique) > 1:
                raise ValueError(
                    "The score contains time-signature changes. "
                    "This extractor currently requires one constant meter."
                )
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


def _read_score_tempo(score: Any, allow_changes: bool = False) -> float | None:
    marks = list(score.flatten().getElementsByClass(tempo.MetronomeMark))
    values = []
    for mark in marks:
        value = mark.getQuarterBPM()
        if value and value > 0 and value not in values:
            values.append(float(value))
    if len(values) > 1:
        if allow_changes:
            return None
        raise ValueError(
            "The score contains tempo changes. Supply --bpm to use one constant rehearsal tempo."
        )
    return values[0] if values else None


def _profile(path: Path) -> dict[str, Any]:
    if not PROFILES_FILE.exists():
        return {}
    profiles = json.loads(PROFILES_FILE.read_text(encoding="utf-8"))
    return profiles.get(path.name, {})


def _measure_number(element: Any) -> int | None:
    value = getattr(element, "measureNumber", None)
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _measure_selection(part: Any, first_measure: int | None,
                       measure_count: int | None) -> tuple[set[int] | None, float, float | None]:
    """Return selected measure numbers, absolute start offset and absolute end offset."""
    if first_measure is None and measure_count is None:
        return None, 0.0, None

    start = first_measure or 1
    if start < 1 or (measure_count is not None and measure_count < 1):
        raise ValueError("Measure numbers and measure count must be positive.")

    measures = list(part.getElementsByClass(stream.Measure))
    numbered: dict[int, Any] = {}
    for measure_obj in measures:
        try:
            number = int(measure_obj.number)
        except (TypeError, ValueError):
            continue
        numbered[number] = measure_obj

    if start not in numbered:
        available = ", ".join(str(n) for n in sorted(numbered))
        raise ValueError(f"Measure {start} was not found. Available numbered measures: {available}")

    end = start + measure_count - 1 if measure_count is not None else max(numbered)
    if end > max(numbered):
        raise ValueError(
            f"Requested range ends at measure {end}, but the part ends at measure {max(numbered)}."
        )
    selected_numbers = {n for n in numbered if start <= n <= end}
    if selected_numbers != set(range(start, end + 1)):
        missing = sorted(set(range(start, end + 1)) - selected_numbers)
        raise ValueError("Missing measure numbers in the requested range: "
                         + ", ".join(str(n) for n in missing))
    if not selected_numbers:
        raise ValueError(f"No measures found in the requested range {start}..{end}.")

    first_obj = numbered[min(selected_numbers)]
    last_obj = numbered[max(selected_numbers)]
    absolute_start = float(first_obj.getOffsetBySite(part))
    next_numbers = [n for n in numbered if n > max(selected_numbers)]
    if next_numbers:
        absolute_end = float(numbered[min(next_numbers)].getOffsetBySite(part))
    else:
        absolute_end = float(last_obj.getOffsetBySite(part)) + float(
            max(last_obj.duration.quarterLength, last_obj.barDuration.quarterLength)
        )
    return selected_numbers, absolute_start, absolute_end


def list_parts(path: Path) -> list[dict[str, Any]]:
    score = converter.parse(str(path))
    return [{"number": i, "name": part.partName or f"Part {i}"}
            for i, part in enumerate(score.parts, 1)]


def extract(path: Path, part_choice: str = "1", lyric_number: int = 1,
            bpm: float | None = None, first_measure: int | None = None,
            measure_count: int | None = None, language: str | None = None,
            lyrics_audit: dict[str, Any] | None = None) -> dict[str, Any]:
    score = converter.parse(str(path))
    parts = list(score.parts)
    if not parts:
        raise ValueError("No parts were found in the MusicXML.")
    part_number, part = _resolve_part(parts, part_choice)
    ts = _first_time_signature(score, part)
    score_bpm = _read_score_tempo(score, allow_changes=bpm is not None)
    effective_bpm = float(bpm if bpm is not None else score_bpm or 0)
    if not math.isfinite(effective_bpm) or effective_bpm <= 0:
        raise ValueError("No valid tempo is marked in the score; set --bpm to a positive BPM.")
    if lyric_number < 1:
        raise ValueError("The MusicXML lyric number must be a positive integer.")

    selected_numbers, clip_start, clip_end = _measure_selection(
        part, first_measure, measure_count
    )
    raw_lyrics = read_part_lyrics(path, part_number, lyric_number) if path.exists() else {}
    measure_starts = {}
    for measure_obj in part.getElementsByClass(stream.Measure):
        try:
            measure_starts[int(measure_obj.number)] = float(measure_obj.getOffsetBySite(part))
        except (TypeError, ValueError):
            continue

    audit_by_measure = {}
    if lyrics_audit:
        audit_summary = lyrics_audit.get("summary", {}).get(
            "lyrics_audit", lyrics_audit.get("lyrics_audit", lyrics_audit)
        )
        for part_audit in audit_summary.get("by_part", []):
            audit_name = str(part_audit.get("part_name") or "").casefold()
            selected_name = str(part.partName or "").casefold()
            if audit_name:
                part_matches = audit_name == selected_name
            else:
                part_matches = int(part_audit.get("part_index", -1)) == part_number
            if part_matches:
                for measure_audit in part_audit.get("measures", []):
                    verse = measure_audit.get("verse")
                    if verse is None or int(verse) == lyric_number:
                        audit_by_measure[int(measure_audit["measure"])] = measure_audit

    flat_part = part.flatten()
    candidates = []
    for element in flat_part.notesAndRests:
        measure_number = _measure_number(element)
        if selected_numbers is not None and measure_number not in selected_numbers:
            continue
        absolute_start = float(element.offset)
        duration_beats = float(element.duration.quarterLength)
        if duration_beats <= 0:
            continue
        if isinstance(element, chord.Chord):
            raise ValueError(
                f"Part {part_number} contains a chord at beat {absolute_start}; "
                "select a monophonic vocal part."
            )
        if not isinstance(element, (note.Note, note.Rest)):
            continue
        lyric = next(
            (item for item in element.lyrics
             if str(item.number or 1) == str(lyric_number)),
            None,
        )
        measure_start = measure_starts.get(measure_number, 0.0)
        local_start = round(absolute_start - measure_start, 6)
        raw_key = (measure_number, local_start, round(duration_beats, 6),
                   None if element.isRest else int(element.pitch.midi))
        raw_queue = raw_lyrics.get(raw_key, [])
        raw_payload = raw_queue.pop(0) if raw_queue else None
        if path.exists() and lyric is not None and lyric.text and raw_payload is None:
            raise ValueError(
                "Could not align the original MusicXML lyric markup with "
                f"part {part_number}, measure {measure_number}, beat {local_start:g}. "
                "The extractor will not silently discard elision/component markup."
            )
        candidates.append((element, absolute_start, duration_beats, lyric, raw_payload))

    if not candidates:
        raise ValueError(f"No notes or rests found in part {part_number} for the selected measures.")
    if language is not None and not any(lyric is not None or raw_payload is not None
                                      for _, _, _, lyric, raw_payload in candidates):
        raise ValueError(
            f"No lyrics were found for language {language!r} "
            f"(MusicXML lyric number {lyric_number}) in the selected part and measures."
        )

    if clip_end is None:
        clip_start = 0.0
        measure_objects = list(part.getElementsByClass(stream.Measure))
        if measure_objects:
            last_measure = measure_objects[-1]
            clip_end = float(last_measure.getOffsetBySite(part)) + float(
                max(last_measure.duration.quarterLength,
                    last_measure.barDuration.quarterLength)
            )
        else:
            clip_end = max(start + duration for _, start, duration, _, _ in candidates)

    events = []
    for element, absolute_start, duration_beats, lyric, raw_payload in candidates:
        relative_start = absolute_start - clip_start
        events.append({
            "start_beats": relative_start,
            "score_start_beats": absolute_start,
            "duration_beats": duration_beats,
            "start_seconds": relative_start * 60.0 / effective_bpm,
            "score_start_seconds": absolute_start * 60.0 / effective_bpm,
            "duration_seconds": duration_beats * 60.0 / effective_bpm,
            "midi": None if element.isRest else int(element.pitch.midi),
            "text": (raw_payload or {}).get("text", lyric.text if lyric else None),
            "syllabic": (raw_payload or {}).get("syllabic", lyric.syllabic if lyric else None),
            "lyric_fragments": (raw_payload or {}).get("lyric_fragments"),
            "is_elision": (raw_payload or {}).get("is_elision", False),
            "has_extend": (raw_payload or {}).get("has_extend", False),
            "lyric_children": (raw_payload or {}).get("lyric_children"),
            "lyric_markup": (raw_payload or {}).get("lyric_markup"),
            "lyric_attributes": (raw_payload or {}).get("lyric_attributes"),
            "lyric_number": lyric_number if (lyric or raw_payload) else None,
            "tie": element.tie.type if element.tie else None,
            "measure": _measure_number(element),
            "lyrics_audit": audit_by_measure.get(_measure_number(element)),
        })

    events.sort(key=lambda event: (event["start_beats"], event["midi"] or -1))
    clip_duration = max(0.0, clip_end - clip_start)
    return {
        "source": path.name,
        "part": {"number": part_number, "name": part.partName or f"Part {part_number}"},
        "text": {"language": language, "lyric_number": lyric_number},
        "tempo": {"score_bpm": score_bpm, "bpm": effective_bpm,
                  "overridden": bpm is not None},
        "meter": {"numerator": ts.numerator, "denominator": ts.denominator,
                  "display": f"{ts.numerator}/{ts.denominator}",
                  "quarter_beats_per_measure": float(ts.barDuration.quarterLength)},
        "clip": {"first_measure": min(selected_numbers) if selected_numbers else None,
                 "last_measure": max(selected_numbers) if selected_numbers else None,
                 "score_start_beats": clip_start},
        "duration_beats": clip_duration,
        "duration_seconds": clip_duration * 60.0 / effective_bpm,
        "events": events,
        "lyrics_audit": (lyrics_audit.get("summary", {}).get("lyrics_audit",
                          lyrics_audit.get("lyrics_audit", lyrics_audit))
                         if lyrics_audit else None),
    }


def resolve_lyric_selection(args: Any, profile: dict[str, Any]) -> tuple[int, str | None]:
    """Resolve an explicit lyric number and its language without losing either."""
    language_map = profile.get("languages", {})
    if args.lyric_number is not None:
        lyric_number = int(args.lyric_number)
        language = args.language
    elif args.verse is not None:
        lyric_number = int(args.verse)
        language = args.language
    elif args.language:
        if args.language not in language_map:
            raise ValueError(
                f"No mapping for language {args.language!r}; use --lyric-number "
                "together with --language."
            )
        lyric_number = int(language_map[args.language]["lyric_number"])
        language = args.language
    else:
        lyric_number = int(profile.get("default_lyric_number", 1))
        language = profile.get("default_language")

    if language:
        available = profile.get("available_lyric_numbers", {}).get(language)
        if available is None:
            mapped = language_map.get(language, {}).get("lyric_number")
            available = [mapped] if mapped is not None else []
        if lyric_number not in [int(item) for item in available]:
            raise ValueError(
                f"MusicXML lyric number {lyric_number} is not registered for "
                f"language {language!r}; available: {available}."
            )
    return lyric_number, language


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
    parser.add_argument("--lyrics-audit", type=Path,
                        help="optional lyrics_audit JSON returned by osap-omr")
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
    try:
        lyric_number, language = resolve_lyric_selection(args, profile)
    except ValueError as exc:
        parser.error(str(exc))

    audit_data = (json.loads(args.lyrics_audit.read_text(encoding="utf-8"))
                  if args.lyrics_audit else None)
    result = extract(args.input, args.part, lyric_number, args.bpm,
                     args.from_measure, args.measures, language, audit_data)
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
