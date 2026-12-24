"""Evaluate Catalan G2P candidates without changing the reviewed corpus."""
import argparse
import json
from pathlib import Path

from review_lexical_units import build_units


def _candidate(text, transcribe, cache):
    normalized = text.casefold().strip()
    if normalized not in cache:
        try:
            ipa = transcribe(text)
            cache[normalized] = (ipa or None, None if ipa else "empty output")
        except Exception as exc:
            cache[normalized] = (None, str(exc))
    return cache[normalized]


def evaluate(corpus, transcribe, provider):
    """Evaluate original score-word records; fragments remain flagged for review."""
    records = []
    cache = {}
    for record in corpus["records"]:
        if record.get("language") != "ca":
            continue
        word = record["text"]
        parts = [p.strip(".,;:!?") for p in word.split("‿")]
        parts = [p for p in parts if p]
        normalized = "‿".join(parts)
        if normalized not in cache:
            try:
                ipa = "‿".join(transcribe(p) for p in parts) if parts else ""
                cache[normalized] = (ipa or None, None if ipa else "empty output")
            except Exception as exc:
                cache[normalized] = (None, str(exc))
        ipa, error = cache[normalized]
        records.append({
            "id": record["id"], "text": word, "part": record.get("part"),
            "lyric_number": record.get("lyric_number"),
            "measure_numbers": record.get("measure_numbers", []),
            "syllables": [{
                "text": syllable.get("text"),
                "musical_syllable_text": syllable.get("musical_syllable_text"),
                "is_elision": syllable.get("is_elision", False),
                "component_index": syllable.get("component_index"),
                "component_count": syllable.get("component_count"),
                "measure": syllable.get("measure"),
                "event_index": syllable.get("event_index"),
            } for syllable in record.get("syllables", [])],
            "candidate_ipa": ipa, "error": error, "normalized_text": normalized,
            "input_unit": "score_token", "lexical_review_required": True,
            "review_status": "pending", "alignment_status": "pending",
        })
    return {"schema_version": 1, "provider": provider, "language": "ca",
            "evaluation_unit": "score_token", "records": records}


def evaluate_lexical_units(corpus, groups, transcribe, provider):
    """Evaluate explicitly reviewed whole-word spellings, retaining score syllables."""
    units = build_units(corpus, groups)["units"]
    records = []
    cache = {}
    for index, unit in enumerate(units, start=1):
        if unit.get("language") != "ca":
            continue
        ipa, error = _candidate(unit["text"], transcribe, cache)
        records.append({
            "id": f"lexical-{index:05d}",
            "text": unit["text"],
            "record_ids": list(unit["record_ids"]),
            "part": unit.get("part"),
            "source": unit.get("source"),
            "candidate_ipa": ipa,
            "error": error,
            "input_unit": "reviewed_lexical_word",
            "lexical_review_required": False,
            "review_status": "pending",
            "alignment_status": "pending",
            "syllables": [{
                "text": syllable.get("text"),
                "components": list(syllable.get("components", [])),
                "manual_ipa": syllable.get("manual_ipa"),
                "measure": syllable.get("measure"),
                "event_index": syllable.get("event_index"),
            } for syllable in unit.get("syllables", [])],
            "syllable_alignment": "pending",
        })
    return {"schema_version": 1, "provider": provider, "language": "ca",
            "evaluation_unit": "reviewed_lexical_word", "records": records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--groups", type=Path,
                        help="JSON array of manually reviewed lexical groups")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.corpus.resolve() == args.out.resolve():
        parser.error("output must not overwrite the source corpus")
    if args.groups and args.groups.resolve() == args.out.resolve():
        parser.error("output must not overwrite the lexical groups")
    try:
        import epitran
    except ImportError:
        parser.error("Install optional dependency: python -m pip install epitran")
    from importlib.metadata import version
    engine = epitran.Epitran("cat-Latn")
    corpus = json.loads(args.corpus.read_text(encoding="utf-8"))
    provider = "epitran " + version("epitran") + " cat-Latn"
    if args.groups:
        groups = json.loads(args.groups.read_text(encoding="utf-8"))
        report = evaluate_lexical_units(corpus, groups, engine.transliterate, provider)
    else:
        report = evaluate(corpus, engine.transliterate, provider)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Evaluated {len(report['records'])} Catalan {report['evaluation_unit']} records: {args.out}")


if __name__ == "__main__":
    main()
