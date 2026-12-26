"""Export an extracted vocal line to an OpenUtau-Chiaki/DiffSinger score.

This is the bridge to a real singing renderer. It keeps one musical note for
each MusicXML syllable and represents melismas with '+' continuation notes.
Elisions spanning multiple lexical components are refused by default because
a single note cannot safely be guessed into two phonetic words.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from extract_score import _profile, extract
from prepare_lyrics import prepare


TICKS_PER_QUARTER = 480


def _phonemizer_items(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if not isinstance(payload, dict):
        return []
    items = payload.get("phonemizers")
    if items is None and isinstance(payload.get("result"), dict):
        items = payload["result"].get("phonemizers")
    return [item for item in (items or []) if isinstance(item, dict)]


def select_phonemizer(payload: Any, language: str) -> str:
    """Select an installed CHiAKi phonemizer by language, never by guess."""
    aliases = {
        "ca": ("ca", "catalan", "català"),
        "en": ("en", "english"),
    }
    raw_aliases = aliases.get(language)
    if not raw_aliases:
        raise ValueError(f"Unsupported language code: {language}")
    wanted = tuple(re.sub(r"[^a-z0-9+]", "", value.casefold()) for value in raw_aliases)
    items = _phonemizer_items(payload)
    exact = []
    approximate = []
    for item in items:
        identifier = str(item.get("id") or "")
        fields = [
            str(item.get("language") or ""),
            str(item.get("tag") or ""),
            str(item.get("name") or ""),
            identifier,
        ]
        normalized = [re.sub(r"[^a-z0-9+]", "", value.casefold()) for value in fields]
        if normalized[0] in wanted or normalized[1] in wanted:
            exact.append(identifier)
        elif any(any(alias.replace(" ", "") in value for alias in wanted[1:])
                 for value in normalized[1:]):
            approximate.append(identifier)
    # Prefer an exact language/tag match (English) over approximate variants
    # such as English+, ARPA+, or a dialect-specific extension.
    candidates = [value for value in (exact if exact else approximate) if value]
    if not candidates:
        available = ", ".join(
            f"{item.get('id')} [{item.get('language') or item.get('tag') or item.get('name')}]"
            for item in items
        )
        raise ValueError(
            f"No installed CHiAKi phonemizer was identified for {language!r}. "
            f"Available: {available or 'none'}"
        )
    if len(set(candidates)) > 1:
        raise ValueError(
            f"More than one phonemizer matches {language!r}: "
            + ", ".join(dict.fromkeys(candidates))
            + ". Pass --phonemizer explicitly."
        )
    return candidates[0]


def build_score(
    extracted: dict[str, Any],
    prepared: dict[str, Any],
    singer: str,
    phonemizer: str,
    allow_unverified_elisions: bool = False,
    use_word_level_lyrics: bool = True,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build the CLI score and a traceability report from extractor outputs."""
    events = extracted.get("events") or []
    syllables = prepared.get("syllables") or []
    if not events:
        raise ValueError("The extracted score has no events.")
    if not syllables:
        raise ValueError("The prepared lyric has no syllables.")

    primary: dict[int, dict[str, Any]] = {}
    continuation: dict[int, dict[str, Any]] = {}
    for syllable in syllables:
        first = syllable.get("event_index")
        if first is not None:
            primary[int(first)] = syllable
        for item in syllable.get("pitch_events") or []:
            event_index = item.get("event_index")
            if event_index is not None and int(event_index) != first:
                continuation[int(event_index)] = syllable

    word_starts: dict[int, str] = {}
    word_continuations: set[int] = set()
    warnings: list[str] = []
    unverified_word_tokens = 0
    word_group_count = 0
    # A word spanning an elided event cannot be exported independently:
    # placing it as a whole would bypass the multi-component safety check.
    multi_component_events = {
        int(syllable["event_index"])
        for syllable in syllables
        if syllable.get("event_index") is not None
        and len([fragment for fragment in (syllable.get("lyric_fragments") or [])
                 if str(fragment.get("text") or "").strip()]) > 1
    }
    if use_word_level_lyrics:
        for word in prepared.get("words") or []:
            if (not word.get("complete", False)
                    or word.get("segmentation_source") != "musicxml_syllabic"):
                unverified_word_tokens += 1
                continue
            word_text = str(word.get("text") or "").strip()
            event_indices = [int(value) for value in (word.get("event_indices") or [])]
            if not word_text or not event_indices:
                continue
            if multi_component_events.intersection(event_indices):
                warnings.append(f"Word {word_text!r} touches a multi-component event; "
                                "word-level placement is disabled for this word.")
                continue
            first_event = event_indices[0]
            if first_event in word_starts or first_event in word_continuations:
                raise ValueError(
                    f"Two lexical words share event {first_event}; this may be an elision. "
                    "The exporter will not guess how to pronounce it."
                )
            word_starts[first_event] = word_text
            word_group_count += 1
            for event_index in event_indices[1:]:
                if event_index in word_starts:
                    raise ValueError(
                        f"Two lexical words share event {event_index}; "
                        "the exporter will not guess how to pronounce the elision."
                    )
                word_continuations.add(event_index)
    if unverified_word_tokens:
        warnings.append(
            f"{unverified_word_tokens} MusicXML token(s) lack confirmed word boundaries; "
            "they remain syllabic and are not joined automatically."
        )
    notes: list[dict[str, Any]] = []
    trace: list[dict[str, Any]] = []
    event_to_note_index: dict[int, int] = {}
    pending_tie: int | None = None
    last_sung = False

    for index, event in enumerate(events):
        duration = round(float(event.get("duration_beats") or 0) * TICKS_PER_QUARTER)
        if duration <= 0:
            continue
        midi = event.get("midi")
        if midi is None:
            note_index = len(notes)
            notes.append({"rest": duration})
            trace.append({"event_index": index, "note_index": note_index,
                          "kind": "rest", "duration_ticks": duration})
            pending_tie = None
            last_sung = False
            continue

        syllable = primary.get(index)
        continuation_syllable = continuation.get(index)
        if syllable is not None:
            components = [
                str(item.get("text") or "").strip()
                for item in syllable.get("lyric_fragments", [])
                if str(item.get("text") or "").strip()
            ]
            if not components:
                components = [
                    str(item).strip() for item in (syllable.get("components") or [])
                    if str(item).strip()
                ]
            if use_word_level_lyrics and index in word_starts:
                lyric = word_starts[index]
            elif use_word_level_lyrics and index in word_continuations:
                lyric = "+"
            elif len(components) > 1:
                has_elision = any(
                    item.get("separator_before") == "elision"
                    for item in (syllable.get("lyric_fragments") or [])
                )
                if not has_elision:
                    raise ValueError(
                        f"Multiple space-separated lyric fragments {components!r} share "
                        f"one musical event at measure {event.get('measure')} (event {index}); "
                        "the score must provide at least one note event per separate word."
                    )
                if not allow_unverified_elisions:
                    raise ValueError(
                        f"Elision at measure {event.get('measure')} (event {index}) "
                        f"contains {components!r}. Select a fragment without elisions, "
                        "or explicitly pass --allow-unverified-elisions for an experimental render."
                    )
                lyric = "".join(components)
                warnings.append(
                    f"Experimental elision merge at measure {event.get('measure')}: "
                    f"{components!r} -> {lyric!r}; pronunciation is unverified."
                )
            else:
                lyric = components[0] if components else str(syllable.get("text") or "").strip()
            if not lyric:
                raise ValueError(f"Empty lyric on musical event {index}.")
            note_index = len(notes)
            item = {"lyric": lyric, "tone": int(midi), "duration": duration}
            notes.append(item)
            event_to_note_index[index] = note_index
            trace.append({
                "event_index": index, "note_index": note_index,
                "kind": "lyric", "lyric": lyric,
                "tone_midi": int(midi), "duration_ticks": duration,
                "measure": event.get("measure"),
                "recognition": (syllable.get("recognition") or {}).get("status"),
            })
            if event.get("tie") in ("start", "continue"):
                pending_tie = int(midi)
            else:
                pending_tie = None
            last_sung = True
            continue

        if continuation_syllable is not None:
            lyric = "+"
        elif last_sung:
            # A lyricless pitched event in a vocal staff is a continuation only
            # when the lyric preparer did not already attach it to a syllable.
            lyric = "+"
        else:
            raise ValueError(
                f"Unassigned pitched event {index} at measure {event.get('measure')}; "
                "refusing to invent a lyric."
            )

        if (pending_tie == int(midi)
                and event.get("tie") in ("continue", "stop")
                and notes and "tone" in notes[-1]):
            notes[-1]["duration"] += duration
            event_to_note_index[index] = len(notes) - 1
            trace.append({
                "event_index": index, "note_index": len(notes) - 1,
                "kind": "tie-merged",
                "duration_ticks": duration, "merged_into": len(notes) - 1,
            })
            if event.get("tie") == "stop":
                pending_tie = None
            last_sung = True
            continue

        note_index = len(notes)
        notes.append({"lyric": lyric, "tone": int(midi), "duration": duration})
        event_to_note_index[index] = note_index
        trace.append({
            "event_index": index, "note_index": note_index,
            "kind": "continuation", "lyric": lyric,
            "tone_midi": int(midi), "duration_ticks": duration,
            "measure": event.get("measure"),
        })
        if event.get("tie") in ("start", "continue"):
            pending_tie = int(midi)
        else:
            pending_tie = None
        last_sung = True

    word_groups = []
    if use_word_level_lyrics:
        for word in prepared.get("words") or []:
            if (not word.get("complete", False)
                    or word.get("segmentation_source") != "musicxml_syllabic"):
                continue
            word_text = str(word.get("text") or "").strip()
            event_indices = [int(value) for value in (word.get("event_indices") or [])]
            note_indices = [event_to_note_index[value] for value in event_indices
                            if value in event_to_note_index]
            syllable_texts = [
                str(item.get("text") or "").strip()
                for item in (word.get("syllable_components") or [])
                if str(item.get("text") or "").strip()
            ]
            if word_text and note_indices and not multi_component_events.intersection(event_indices):
                word_groups.append({
                    "text": word_text,
                    "event_indices": event_indices,
                    "note_indices": note_indices,
                    "syllables": syllable_texts,
                    "measure_numbers": list(word.get("measure_numbers") or []),
                })

    meter = extracted.get("meter") or {}
    quarter_beats = float(meter.get("quarter_beats_per_measure") or 0)
    if quarter_beats <= 0:
        raise ValueError("The score does not contain a valid measure length.")
    start_tick = round(quarter_beats * TICKS_PER_QUARTER)
    score = {
        "name": Path(extracted.get("source") or "OSAP Voice").stem,
        "bpm": float((extracted.get("tempo") or {}).get("bpm") or 0),
        "time_signature": [
            int(meter.get("numerator") or 0),
            int(meter.get("denominator") or 0),
        ],
        "start": start_tick,
        "singer": singer,
        "phonemizer": phonemizer,
        "notes": notes,
    }
    if score["bpm"] <= 0 or min(score["time_signature"]) <= 0:
        raise ValueError("Tempo or time signature is invalid.")
    report = {
        "schema_version": 1,
        "renderer": "OpenUtau-Chiaki / DiffSinger",
        "source": extracted.get("source"),
        "part": extracted.get("part"),
        "language": prepared.get("language"),
        "lyric_number": prepared.get("lyric_number"),
        "clip": extracted.get("clip"),
        "bpm": score["bpm"],
        "meter": score["time_signature"],
        "lead_in_ticks": start_tick,
        "event_count": len(events),
        "render_note_count": len(notes),
        "lyric_rendering": ("musicxml_word_groups" if word_group_count else "syllable_level"),
        "word_group_count": word_group_count,
        "unverified_word_tokens": unverified_word_tokens,
        "word_groups": word_groups,
        "elision_policy": (
            "experimental_merge" if allow_unverified_elisions else "refuse_multi_component"
        ),
        "warnings": warnings,
        "events": trace,
        "lyrics_audit": prepared.get("lyrics_audit"),
        "recognition": prepared.get("recognition"),
    }
    return score, report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="MusicXML/MXL source")
    parser.add_argument("--part", default="1")
    parser.add_argument("--language", choices=("ca", "en"), required=True)
    parser.add_argument("--lyric-number", type=int)
    parser.add_argument("--bpm", type=float, default=90)
    parser.add_argument("--from-measure", type=int)
    parser.add_argument("--measures", type=int)
    parser.add_argument("--lyrics-audit", type=Path)
    parser.add_argument("--phonemizers-json", type=Path,
                        help="JSON output from OpenUtau.Cli phonemizers --singer ...")
    parser.add_argument("--phonemizer", help="Explicit OpenUtau phonemizer id")
    parser.add_argument("--singer", required=True, help="Path to the CHiAKi singer folder")
    parser.add_argument("--allow-unverified-elisions", action="store_true")
    parser.add_argument("--syllable-level", action="store_true",
                        help="disable word-level lyric placement for comparison")
    parser.add_argument("--out", type=Path, required=True, help="OpenUtau score JSON")
    args = parser.parse_args()

    if args.phonemizer:
        phonemizer = args.phonemizer
    elif args.phonemizers_json:
        phonemizer = select_phonemizer(
            json.loads(args.phonemizers_json.read_text(encoding="utf-8")),
            args.language,
        )
    else:
        parser.error("Pass --phonemizer or --phonemizers-json from OpenUtau.Cli.")
    audit = (
        json.loads(args.lyrics_audit.read_text(encoding="utf-8"))
        if args.lyrics_audit else None
    )
    profile = _profile(args.input)
    lyric_number = args.lyric_number
    if lyric_number is None:
        language_map = profile.get("languages", {})
        if args.language not in language_map:
            parser.error(f"No default lyric number is registered for {args.language}.")
        lyric_number = int(language_map[args.language]["lyric_number"])
    extracted = extract(
        args.input, part_choice=args.part, lyric_number=lyric_number,
        bpm=args.bpm, first_measure=args.from_measure,
        measure_count=args.measures, language=args.language,
        lyrics_audit=audit,
    )
    prepared = prepare(extracted)
    score, report = build_score(
        extracted, prepared, args.singer, phonemizer,
        allow_unverified_elisions=args.allow_unverified_elisions,
        use_word_level_lyrics=not args.syllable_level,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(score, ensure_ascii=False, indent=2), encoding="utf-8")
    report_path = args.out.with_suffix(".report.json")
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"Exported {report['render_note_count']} OpenUtau notes "
        f"({args.language}, lyric {lyric_number}, {phonemizer})."
    )
    print(f"Score: {args.out}")
    print(f"Trace: {report_path}")


if __name__ == "__main__":
    main()
