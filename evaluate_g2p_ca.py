"""Evaluate Catalan G2P candidates without changing the reviewed corpus."""
import argparse
import json
from pathlib import Path


def evaluate(corpus, transcribe, provider):
    """Return a separate report; never overwrite human review or alignment."""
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
            "measure_numbers": record.get("measure_numbers", []),
            "candidate_ipa": ipa, "error": error, "normalized_text": normalized,
            "input_unit": "score_token", "lexical_review_required": True,
            "review_status": "pending", "alignment_status": "pending",
        })
    return {"schema_version": 1, "provider": provider, "language": "ca",
            "records": records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.corpus.resolve() == args.out.resolve():
        parser.error("output must not overwrite the source corpus")
    try:
        import epitran
    except ImportError:
        parser.error("Install optional dependency: python -m pip install epitran")
    from importlib.metadata import version
    engine = epitran.Epitran("cat-Latn")
    corpus = json.loads(args.corpus.read_text(encoding="utf-8"))
    report = evaluate(corpus, engine.transliterate, "epitran " + version("epitran") + " cat-Latn")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Evaluated {len(report['records'])} Catalan word occurrences: {args.out}")


if __name__ == "__main__":
    main()
