"""Build a reviewable, score-grounded corpus for comparing G2P candidates.

No pronunciation is inferred here. Candidate IPA and human review fields start
empty/pending; the MusicXML syllabification and score locations are preserved.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def build_corpus(documents: list[dict[str, Any]]) -> dict[str, Any]:
    records: list[dict[str, Any]] = []
    for document in documents:
        language = document.get("language")
        syllables_by_id = {item["id"]: item for item in document.get("syllables", [])}
        part = document.get("part") or {}
        for word in document.get("words", []):
            component_map = word.get("syllable_components")
            if component_map:
                syllables = []
                for component in component_map:
                    source_syllable = syllables_by_id.get(component.get("syllable_id"))
                    if source_syllable is None:
                        continue
                    syllables.append({
                        **source_syllable,
                        "text": component.get("text", source_syllable.get("text")),
                        "components": [component.get("text", source_syllable.get("text"))],
                        "lexical_component": component.get("text"),
                        "musical_syllable_text": component.get(
                            "musical_syllable_text", source_syllable.get("text")
                        ),
                        "is_elision": bool(component.get(
                            "is_elision", source_syllable.get("is_elision")
                        )),
                        "component_index": component.get("component_index", 0),
                        "component_count": component.get("component_count", 1),
                        "syllabic": component.get("syllabic", source_syllable.get("syllabic")),
                    })
            else:
                # Backward compatibility for prepared lyric JSON created before
                # lexical component mappings were added.
                syllables = [syllables_by_id[sid] for sid in word.get("syllable_ids", [])
                             if sid in syllables_by_id]
            records.append({
                "id": f"g2p-{len(records) + 1:05d}",
                "language": language,
                "lyric_number": document.get("lyric_number"),
                "text": word.get("text", ""),
                "source": document.get("source"),
                "part": part.get("name"),
                "part_number": part.get("number"),
                "measure_numbers": list(word.get("measure_numbers", [])),
                "segmentation_source": word.get("segmentation_source", "unknown"),
                "complete": word.get("complete"),
                "lexical_review_required": True,
                "event_indices": list(word.get("event_indices", [])),
                "syllables": [{
                    "text": syllable.get("text"),
                    "components": list(syllable.get("components", [])),
                    "is_elision": bool(syllable.get("is_elision")),
                    "lexical_component": syllable.get("lexical_component"),
                    "musical_syllable_text": syllable.get("musical_syllable_text"),
                    "component_index": syllable.get("component_index"),
                    "component_count": syllable.get("component_count"),
                    "syllabic": syllable.get("syllabic"),
                    "measure": syllable.get("measure"),
                    "event_index": syllable.get("event_index"),
                    "manual_ipa": syllable.get("phonemes"),
                } for syllable in syllables],
                "candidate_ipa": None,
                "candidate_provider": None,
                "review_status": "pending",
                "alignment_status": "pending",
                "review_notes": "",
            })
    return {
        "schema_version": 1,
        "purpose": "Human-reviewed evaluation corpus for grapheme-to-phoneme candidates.",
        "pronunciation_policy": (
            "Do not infer or auto-fill IPA in this file. Record candidate output, "
            "provider/version and human review separately."
        ),
        "records": records,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path,
                        help="Prepared lyric JSON files from prepare_lyrics.py")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    documents = [json.loads(path.read_text(encoding="utf-8")) for path in args.inputs]
    corpus = build_corpus(documents)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(corpus, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Created {len(corpus['records'])} word records from {len(documents)} score extracts.")
    print(f"Written: {args.out}")


if __name__ == "__main__":
    main()
