"""Build explicitly reviewed lexical units from score-token occurrences.

A grouping file maps consecutive corpus record IDs to a manually supplied word.
No automatic joining or phoneme-to-note alignment is performed.
"""
import argparse
import json
from pathlib import Path


def build_units(corpus, groups):
    corpus_records = corpus.get("records", [])
    records = {record["id"]: record for record in corpus_records}
    positions_by_stream = {}
    for record in corpus_records:
        stream_key = (
            record.get("language"),
            record.get("part"),
            record.get("source"),
            record.get("lyric_number"),
        )
        positions_by_stream.setdefault(stream_key, []).append(record["id"])

    position_by_id = {
        record_id: position
        for stream_ids in positions_by_stream.values()
        for position, record_id in enumerate(stream_ids)
    }

    used = set()
    units = []
    for group in groups:
        ids = group["record_ids"]
        if not ids or len(ids) != len(set(ids)) or used.intersection(ids):
            raise ValueError("Empty or repeated record IDs")
        if any(record_id not in records for record_id in ids):
            raise ValueError("Unknown record ID")

        items = [records[record_id] for record_id in ids]
        stream_keys = {
            (record.get("language"), record.get("part"), record.get("source"),
             record.get("lyric_number"))
            for record in items
        }
        if len(stream_keys) != 1:
            raise ValueError("Group must belong to one language, part and source (and lyric number)")
        stream_key = next(iter(stream_keys))

        positions = [position_by_id[record_id] for record_id in ids]
        if positions != sorted(positions):
            raise ValueError("Record IDs must follow score-corpus order")
        if positions != list(range(positions[0], positions[0] + len(positions))):
            raise ValueError("Grouped records must be consecutive within their score stream")

        text = group.get("text", "")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("A reviewed lexical spelling is required")

        syllables = [syllable for record in items
                     for syllable in record.get("syllables", [])]
        if not syllables:
            raise ValueError("A lexical unit must contain at least one score syllable")

        used.update(ids)
        units.append({
            "text": text.strip(),
            "record_ids": ids,
            "language": items[0]["language"],
            "lyric_number": items[0].get("lyric_number"),
            "part": items[0]["part"],
            "source": items[0]["source"],
            "syllables": syllables,
            "candidate_ipa": None,
            "alignment_status": "pending",
        })

    return {
        "schema_version": 1,
        "units": units,
        "unassigned_record_ids": [
            record["id"] for record in corpus_records if record["id"] not in used
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("groups", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.resolve() in (args.corpus.resolve(), args.groups.resolve()):
        parser.error("output must not overwrite inputs")
    result = build_units(
        json.loads(args.corpus.read_text(encoding="utf-8")),
        json.loads(args.groups.read_text(encoding="utf-8")),
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
