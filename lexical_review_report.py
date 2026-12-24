"""Create a neutral, context-rich lexical review queue from a G2P corpus.

This report deliberately proposes no word joins: MusicXML token boundaries,
elisions and lexical word boundaries must be reviewed by a person.
"""
import argparse
import json
from pathlib import Path


def build_review_report(corpus):
    records = corpus.get("records", [])
    streams = {}
    for record in records:
        key = (record.get("language"), record.get("part"), record.get("source"),
               record.get("lyric_number"))
        streams.setdefault(key, []).append(record)

    report = []
    for key, items in streams.items():
        for index, record in enumerate(items):
            syllables = record.get("syllables", [])
            previous = items[index - 1] if index else None
            following = items[index + 1] if index + 1 < len(items) else None
            source = record.get("segmentation_source", "unknown")
            flags = []
            if source in ("musicxml_single_unverified", "musicxml_syllabic_incomplete"):
                flags.append("word_boundary_not_confirmed")
            if source == "musicxml_syllabic_incomplete":
                flags.append("musicxml_group_interrupted")
            if any(syllable.get("is_elision") for syllable in syllables):
                flags.append("contains_elision_components")
            if any(len(syllable.get("components", [])) > 1 for syllable in syllables):
                flags.append("one_musical_syllable_has_multiple_components")

            report.append({
                "record_id": record.get("id"),
                "language": key[0],
                "part": key[1],
                "lyric_number": key[3],
                "source": key[2],
                "score_text": record.get("text", ""),
                "measure_numbers": list(record.get("measure_numbers", [])),
                "event_indices": list(record.get("event_indices", [])),
                "segmentation_source": source,
                "complete": record.get("complete"),
                "review_priority": "high" if source == "musicxml_syllabic_incomplete" else "normal",
                "syllables": syllables,
                "context_before": ({
                    "record_id": previous.get("id"),
                    "text": previous.get("text", ""),
                    "measure_numbers": list(previous.get("measure_numbers", [])),
                } if previous else None),
                "context_after": ({
                    "record_id": following.get("id"),
                    "text": following.get("text", ""),
                    "measure_numbers": list(following.get("measure_numbers", [])),
                } if following else None),
                "review_flags": flags,
                "review_status": "pending",
                "reviewed_lexical_text": None,
                "review_notes": "",
            })

    return {
        "schema_version": 1,
        "purpose": "Neutral human review queue; no automatic lexical reconstruction.",
        "policy": (
            "Do not treat a MusicXML single token as a confirmed whole word. "
            "Do not merge tokens or split elisions automatically. Confirm spelling "
            "and lexical boundaries against the source edition before approval."
        ),
        "records": report,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.resolve() == args.corpus.resolve():
        parser.error("output must not overwrite the input corpus")
    result = build_review_report(json.loads(args.corpus.read_text(encoding="utf-8")))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Created {len(result['records'])} lexical review entries: {args.out}")


if __name__ == "__main__":
    main()
