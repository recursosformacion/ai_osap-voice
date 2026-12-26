"""Prepare MusicXML lyric events as syllables, words and sustained-vowel spans.

This module deliberately does not synthesize audio or guess phonemes. It preserves
score syllabification and exposes a stable input contract for G2P evaluation.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ELISION_MARK = "‿"


def _components(text: str) -> list[str]:
    return [piece.strip() for piece in text.split(ELISION_MARK) if piece.strip()]


def prepare(data: dict[str, Any],
            pronunciation_overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    language = (data.get("text") or {}).get("language")
    if not language:
        raise ValueError("The extracted score has no language. Re-extract it with --language.")
    events = data.get("events")
    if not isinstance(events, list) or not events:
        raise ValueError("The extracted score contains no musical events.")

    overrides = (pronunciation_overrides or {}).get(language, {})
    syllables: list[dict[str, Any]] = []
    words: list[dict[str, Any]] = []
    warnings: list[str] = []
    open_word: dict[str, Any] | None = None
    last_syllable: dict[str, Any] | None = None
    pending_tie: tuple[int, int] | None = None

    def close_word(incomplete: bool = False) -> None:
        nonlocal open_word
        if open_word is None:
            return
        measures = sorted(set(open_word["measure_numbers"]))
        word = {
            "id": f"w{len(words) + 1:04d}",
            "text": "".join(open_word["parts"]),
            "syllable_ids": list(open_word["syllable_ids"]),
            "syllable_components": list(open_word["syllable_components"]),
            "event_indices": list(open_word["event_indices"]),
            "measure_numbers": measures,
            "complete": not incomplete,
            "segmentation_source": ("musicxml_syllabic_incomplete" if incomplete else "musicxml_syllabic"),
        }
        words.append(word)
        if incomplete:
            warnings.append(
                f"Word {word['id']} was not closed by a MusicXML 'end' syllable."
            )
        open_word = None

    def append_lexical_component(component_text: str, component_syllabic: str,
                                  event_index: int, syllable_id: str,
                                  measure_number: int | None,
                                  musical_syllable_text: str,
                                  is_elision: bool,
                                  component_index: int,
                                  component_count: int) -> None:
        nonlocal open_word
        if component_syllabic not in ("single", "begin", "middle", "end"):
            warnings.append(
                f"Event {event_index} has unknown component syllabic value "
                f"{component_syllabic!r}; treated as single."
            )
            component_syllabic = "single"

        if component_syllabic == "single":
            close_word(incomplete=open_word is not None)
        elif component_syllabic == "begin":
            close_word(incomplete=open_word is not None)
            open_word = {"parts": [], "syllable_ids": [], "syllable_components": [],
                         "event_indices": [], "measure_numbers": [],
                         "incomplete_start": False}
        elif component_syllabic in ("middle", "end") and open_word is None:
            open_word = {"parts": [], "syllable_ids": [], "syllable_components": [],
                         "event_indices": [], "measure_numbers": [],
                         "incomplete_start": True}
            warnings.append(
                f"Event {event_index} begins with syllabic={component_syllabic!r}; "
                "an implicit word start was created."
            )

        if component_syllabic in ("begin", "middle", "end"):
            open_word["parts"].append(component_text)
            if syllable_id not in open_word["syllable_ids"]:
                open_word["syllable_ids"].append(syllable_id)
            open_word["syllable_components"].append({
                "syllable_id": syllable_id, "text": component_text,
                "syllabic": component_syllabic,
                "musical_syllable_text": musical_syllable_text,
                "is_elision": is_elision, "component_index": component_index,
                "component_count": component_count,
                "event_index": event_index, "measure": measure_number,
            })
            if event_index not in open_word["event_indices"]:
                open_word["event_indices"].append(event_index)
            if measure_number is not None and measure_number not in open_word["measure_numbers"]:
                open_word["measure_numbers"].append(measure_number)
        else:
            words.append({
                "id": f"w{len(words) + 1:04d}",
                "text": component_text,
                "syllable_ids": [syllable_id],
                "syllable_components": [{
                    "syllable_id": syllable_id, "text": component_text,
                    "syllabic": component_syllabic,
                    "musical_syllable_text": musical_syllable_text,
                    "is_elision": is_elision, "component_index": component_index,
                    "component_count": component_count,
                    "event_index": event_index, "measure": measure_number,
                }],
                "event_indices": [event_index],
                "measure_numbers": [measure_number] if measure_number is not None else [],
                "complete": True,
                "segmentation_source": "musicxml_single_unverified",
            })

        if component_syllabic == "end":
            close_word(incomplete=bool(open_word and open_word.get("incomplete_start")))

    for event_index, event in enumerate(events):
        text = event.get("text")
        midi = event.get("midi")
        tie = event.get("tie")

        if text is None or not str(text).strip():
            if midi is None:
                last_syllable = None
                pending_tie = None
                continue
            if last_syllable is not None:
                continuation_audit = event.get("lyrics_audit")
                if continuation_audit:
                    continuation_incidences = continuation_audit.get("incidences", [])
                    recognition = last_syllable["recognition"]
                    for incidence in continuation_incidences:
                        if incidence not in recognition["incidences"]:
                            recognition["incidences"].append(incidence)
                    recognition["alignment_mode"] = continuation_audit.get(
                        "alignment_mode", recognition.get("alignment_mode")
                    )
                    if (any(item.get("uncertainty") == "high"
                            for item in recognition["incidences"])
                            or any(item.get("kind") == "fallback_non_synalepha_merge"
                                   for item in recognition["incidences"])):
                        recognition["status"] = "doubtful"
                    elif recognition["incidences"] and recognition["status"] != "doubtful":
                        recognition["status"] = "review"
                continuation_kind = "tie" if pending_tie and pending_tie[0] == midi else "melisma"
                last_syllable["note_events"].append(event_index)
                last_syllable["pitch_events"].append({
                    "event_index": event_index,
                    "midi": midi,
                    "start_beats": event.get("start_beats"),
                    "duration_beats": event.get("duration_beats"),
                })
                last_syllable["continuations"].append({
                    "event_index": event_index,
                    "kind": continuation_kind,
                    "start_beats": event.get("start_beats"),
                    "duration_beats": event.get("duration_beats"),
                    "midi": midi,
                    "tie": tie,
                })
                last_syllable["duration_beats"] += float(event.get("duration_beats") or 0)
                if continuation_kind == "tie":
                    last_syllable["tied_event_indices"].append(event_index)
            if tie in ("start", "continue") and midi is not None:
                pending_tie = (midi, event_index)
            elif tie == "stop":
                pending_tie = None
            continue

        pending_tie = None
        text = str(text).strip()
        syllabic = event.get("syllabic") or "single"
        if syllabic not in ("single", "begin", "middle", "end"):
            warnings.append(
                f"Event {event_index} has unknown syllabic value {syllabic!r}; treated as single."
            )
            syllabic = "single"

        syllable_id = f"s{len(syllables) + 1:05d}"
        override = overrides.get(text) or overrides.get(text.casefold())
        lyric_fragments = event.get("lyric_fragments") or []
        components = [str(fragment.get("text", "")).strip()
                      for fragment in lyric_fragments if str(fragment.get("text", "")).strip()]
        if not components:
            components = _components(text)
        audit_measure = event.get("lyrics_audit")
        incidences = (audit_measure or {}).get("incidences", [])
        high_uncertainty = any(item.get("uncertainty") == "high" for item in incidences)
        forced_doubt = any(item.get("kind") == "fallback_non_synalepha_merge"
                           for item in incidences)
        audit_status = ("doubtful" if high_uncertainty or forced_doubt else
                        "review" if incidences else "ok" if audit_measure else "unavailable")
        syllable = {
            "id": syllable_id,
            "text": text,
            "syllabic": syllabic,
            "components": components,
            "lyric_fragments": lyric_fragments,
            "lyric_children": event.get("lyric_children"),
            "lyric_markup": event.get("lyric_markup"),
            "lyric_attributes": event.get("lyric_attributes"),
            "component_syllabic": [fragment.get("syllabic") for fragment in lyric_fragments],
            "is_elision": bool(event.get("is_elision") or ELISION_MARK in text),
            "has_extend": bool(event.get("has_extend", False)),
            "recognition": {
                "status": audit_status,
                "alignment_mode": (audit_measure or {}).get("alignment_mode"),
                "incidences": incidences,
            },
            "event_index": event_index,
            "measure": event.get("measure"),
            "start_beats": event.get("start_beats"),
            "duration_beats": float(event.get("duration_beats") or 0),
            "midi": midi,
            "note_events": [event_index],
            "pitch_events": [{
                "event_index": event_index,
                "midi": midi,
                "start_beats": event.get("start_beats"),
                "duration_beats": event.get("duration_beats"),
            }],
            "tied_event_indices": [],
            "continuations": [],
            "phonemes": override.get("phonemes") if isinstance(override, dict) else None,
            "phoneme_source": "manual_override" if isinstance(override, dict) else "pending",
        }
        syllables.append(syllable)
        last_syllable = syllable

        if lyric_fragments and len(lyric_fragments) > 1:
            # One musical event can carry several elided lexical components.
            # Apply each component's own syllabic boundary without creating
            # extra musical syllables or note attacks.
            for component_index, fragment in enumerate(lyric_fragments):
                component_text = str(fragment.get("text", "")).strip()
                if not component_text:
                    continue
                if fragment.get("separator_before") == "space":
                    # A literal space is a lexical boundary, never a synalepha.
                    # Close any prior word before processing the next token.
                    close_word(incomplete=open_word is not None)
                append_lexical_component(
                    component_text,
                    fragment.get("syllabic") or syllabic,
                    event_index,
                    syllable_id,
                    event.get("measure"),
                    text,
                    syllable["is_elision"],
                    component_index,
                    len(lyric_fragments),
                )
        else:
            append_lexical_component(
                text, syllabic, event_index, syllable_id, event.get("measure"),
                text, syllable["is_elision"], 0, 1
            )

        if tie in ("start", "continue") and midi is not None:
            pending_tie = (midi, event_index)
        elif tie == "stop":
            pending_tie = None
    close_word(incomplete=open_word is not None)

    audit_summary = data.get("lyrics_audit")
    if audit_summary:
        totals = audit_summary.get("totals", {})
        high_total = int(totals.get("high_uncertainty_count", 0) or 0)
        if high_total:
            warnings.append(
                f"OMR audit reports {high_total} high-uncertainty lyric item(s); "
                "only affected measures are marked doubtful when their detail is available."
            )

    return {
        "source": data.get("source"),
        "part": data.get("part"),
        "language": language,
        "lyric_number": (data.get("text") or {}).get("lyric_number"),
        "tempo": data.get("tempo"),
        "meter": data.get("meter"),
        "clip": data.get("clip"),
        "duration_beats": data.get("duration_beats"),
        "duration_seconds": data.get("duration_seconds"),
        "words": words,
        "syllables": syllables,
        "lyrics_audit": audit_summary,
        "recognition": {
            "doubtful_syllables": sum(s["recognition"]["status"] == "doubtful" for s in syllables),
            "review_syllables": sum(s["recognition"]["status"] == "review" for s in syllables),
            "audit_unavailable_syllables": sum(s["recognition"]["status"] == "unavailable" for s in syllables),
        },
        "phonemization": {
            "status": (
                "complete" if syllables and all(s["phonemes"] for s in syllables)
                else "partial" if any(s["phonemes"] for s in syllables)
                else "pending"
            ),
            "method": "manual pronunciation overrides; automatic G2P adapter not selected",
            "phoneme_notation": "IPA",
        },
        "warnings": warnings,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="JSON produced by extract_score.py")
    parser.add_argument("--overrides", type=Path,
                        default=Path(__file__).with_name("pronunciation_overrides.json"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    data = json.loads(args.input.read_text(encoding="utf-8"))
    overrides = {}
    if args.overrides.exists():
        overrides = json.loads(args.overrides.read_text(encoding="utf-8"))
    result = prepare(data, overrides)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"Prepared {len(result['words'])} words and {len(result['syllables'])} "
        f"syllables ({result['language']}); phonemization: "
        f"{result['phonemization']['status']}"
    )
    print(f"Written: {args.out}")


if __name__ == "__main__":
    main()
