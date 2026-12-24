"""Distribute full-word DiffSinger phonemes across the score's syllable notes.

The official phonemizer resolves a complete word first. This tool then assigns
its phoneme sequence to the already-notated syllable notes, using vowel nuclei
and a conservative maximal-onset heuristic. Every result is diagnostic and
requires listening review; ambiguous splits are left unchanged.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


VOWELS = {
    "en": {
        "aa", "ae", "ah", "ao", "aw", "ay", "eh", "er", "ey",
        "ih", "iy", "ow", "oy", "uh", "uw", "ax", "axr",
    },
    "ca": {"a", "e", "i", "o", "u"},
}


def split_phonemes_by_syllable(
    phonemes: list[str], language: str, syllable_count: int
) -> list[list[str]] | None:
    """Split a word's phonemes by vowel nuclei and maximal-onset heuristic."""
    vowels = VOWELS.get(language)
    if not vowels or syllable_count < 1:
        return None
    if any(not isinstance(phone, str) or not phone.strip() for phone in phonemes):
        return None

    nuclei = [
        index for index, phone in enumerate(phonemes)
        if phone.rsplit("/", 1)[-1].casefold() in vowels
    ]
    if len(nuclei) != syllable_count:
        return None

    groups: list[list[str]] = [[] for _ in range(syllable_count)]
    groups[0].extend(phonemes[: nuclei[0] + 1])
    for syllable_index in range(syllable_count - 1):
        left = nuclei[syllable_index]
        right = nuclei[syllable_index + 1]
        between = phonemes[left + 1 : right]
        # Keep the final intervocalic consonant as the next syllable's onset;
        # earlier consonants close the previous syllable.
        if between:
            groups[syllable_index].extend(between[:-1])
            groups[syllable_index + 1].append(between[-1])
        groups[syllable_index + 1].append(phonemes[right])
    groups[-1].extend(phonemes[nuclei[-1] + 1 :])

    if any(not group for group in groups):
        return None
    if any(
        not any(phone.rsplit("/", 1)[-1].casefold() in vowels for phone in group)
        for group in groups
    ):
        return None
    return groups


def _note_start_ticks(score: dict[str, Any]) -> list[int]:
    tick = int(score.get("start") or 0)
    starts = []
    for note in score.get("notes") or []:
        starts.append(tick)
        tick += int(note.get("rest") or note.get("duration") or 0)
    return starts


def apply_phoneme_hints(
    word_score: dict[str, Any],
    word_report: dict[str, Any],
    phonemize_result: dict[str, Any],
    syllable_score: dict[str, Any],
    language: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Apply word-context phoneme hints to individual syllable notes."""
    if word_score.get("bpm") != syllable_score.get("bpm"):
        raise ValueError("Word and syllable scores must use the same tempo.")
    if word_score.get("start") != syllable_score.get("start"):
        raise ValueError("Word and syllable scores must have the same lead-in.")
    word_notes = word_score.get("notes") or []
    syllable_notes = syllable_score.get("notes") or []
    if len(word_notes) != len(syllable_notes):
        raise ValueError("Word and syllable scores must have identical note counts.")
    for left, right in zip(word_notes, syllable_notes):
        if (left.get("tone"), left.get("duration"), "rest" in left) != (
            right.get("tone"), right.get("duration"), "rest" in right
        ):
            raise ValueError("Word and syllable scores must preserve identical note timing and pitches.")

    errors = list(phonemize_result.get("errors") or [])
    parts = phonemize_result.get("parts") or []
    if not parts:
        raise ValueError("The word-level phonemizer returned no parts.")
    for part in parts:
        errors.extend(item for item in part.get("phonemes", []) if item.get("error"))
    if errors:
        raise ValueError(f"Word-level phonemization has errors: {errors[:5]}")

    starts = _note_start_ticks(word_score)
    note_by_tick = {}
    for part in parts:
        for note in part.get("notes", []):
            note_by_tick[int(note.get("tick") or 0)] = (note, part.get("phonemes") or [])

    output = json.loads(json.dumps(syllable_score))
    applied = []
    skipped = []
    for group in word_report.get("word_groups") or []:
        note_indices = [int(value) for value in group.get("note_indices") or []]
        syllables = [str(value).strip() for value in group.get("syllables") or []]
        word = str(group.get("text") or "").strip()
        if len(note_indices) < 2:
            continue
        if len(note_indices) != len(syllables):
            skipped.append({"word": word, "reason": "syllable/note count mismatch"})
            continue
        first_index = note_indices[0]
        if first_index < 0 or first_index >= len(word_notes):
            skipped.append({"word": word, "reason": "first note index out of range"})
            continue
        tick = starts[first_index]
        phoneme_note = note_by_tick.get(tick)
        if phoneme_note is None:
            skipped.append({"word": word, "reason": "word phonemes not found at first note"})
            continue
        source_note, phoneme_table = phoneme_note
        if source_note.get("lyric") != word:
            skipped.append({"word": word, "reason": "phonemizer note lyric mismatch"})
            continue
        indices = source_note.get("phonemes") or []
        phones = [
            str(phoneme_table[int(index)].get("phoneme") or "")
            for index in indices
            if 0 <= int(index) < len(phoneme_table)
        ]
        groups = split_phonemes_by_syllable(phones, language, len(note_indices))
        if groups is None:
            skipped.append({
                "word": word, "reason": "phoneme nuclei do not match score syllables",
                "phonemes": phones, "syllables": syllables,
            })
            continue

        for note_index, syllable, syllable_phones in zip(note_indices, syllables, groups):
            if note_index < 0 or note_index >= len(output["notes"]):
                raise ValueError(f"Note index {note_index} is outside the syllable score.")
            output["notes"][note_index]["lyric"] = (
                f"{syllable}[{' '.join(syllable_phones)}]"
            )
        applied.append({
            "word": word,
            "note_indices": note_indices,
            "syllables": syllables,
            "phonemes": phones,
            "syllable_phonemes": groups,
            "method": "vowel_nuclei_maximal_onset_heuristic",
            "status": "needs_human_listening_review",
        })

    report = {
        "schema_version": 1,
        "language": language,
        "method": "word-level DiffSinger phonemization, redistributed to score syllables",
        "applied_word_count": len(applied),
        "skipped_word_count": len(skipped),
        "applied": applied,
        "skipped": skipped,
        "warnings": [
            "Phoneme-to-syllable division uses a heuristic; verify every result by listening.",
            "Unmatched words remain in their original syllable-level spelling.",
        ],
    }
    return output, report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--word-score", type=Path, required=True)
    parser.add_argument("--word-report", type=Path, required=True)
    parser.add_argument("--word-phonemize", type=Path, required=True)
    parser.add_argument("--syllable-score", type=Path, required=True)
    parser.add_argument("--language", choices=("ca", "en"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    result, report = apply_phoneme_hints(
        json.loads(args.word_score.read_text(encoding="utf-8")),
        json.loads(args.word_report.read_text(encoding="utf-8")),
        json.loads(args.word_phonemize.read_text(encoding="utf-8")),
        json.loads(args.syllable_score.read_text(encoding="utf-8")),
        args.language,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    args.out.with_suffix(".report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"Applied word-context phoneme hints to {report['applied_word_count']} "
        f"word(s); skipped {report['skipped_word_count']}."
    )


if __name__ == "__main__":
    main()
