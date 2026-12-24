"""Build explicitly reviewed lexical units from score-token occurrences.

A grouping file maps a list of corpus record IDs to a manually supplied word.
No automatic joining or phoneme-to-note alignment is performed.
"""
import argparse
import json
from pathlib import Path


def build_units(corpus, groups):
    records = {r["id"]: r for r in corpus["records"]}
    used = set()
    units = []
    for group in groups:
        ids = group["record_ids"]
        if not ids or len(ids) != len(set(ids)) or used.intersection(ids):
            raise ValueError("Empty or repeated record IDs")
        if any(i not in records for i in ids):
            raise ValueError("Unknown record ID")
        items = [records[i] for i in ids]
        if len({(r.get("language"), r.get("part"), r.get("source")) for r in items}) != 1:
            raise ValueError("Group must belong to one language, part and source")
        if not group.get("text", "").strip():
            raise ValueError("A reviewed lexical spelling is required")
        used.update(ids)
        units.append({"text": group["text"], "record_ids": ids,
                      "language": items[0]["language"], "part": items[0]["part"],
                      "source": items[0]["source"],
                      "syllables": [s for r in items for s in r["syllables"]],
                      "candidate_ipa": None, "alignment_status": "pending"})
    return {"schema_version": 1, "units": units,
            "unassigned_record_ids": [r["id"] for r in corpus["records"] if r["id"] not in used]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("corpus", type=Path)
    p.add_argument("groups", type=Path)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    if a.out.resolve() in (a.corpus.resolve(), a.groups.resolve()):
        p.error("output must not overwrite inputs")
    result = build_units(json.loads(a.corpus.read_text(encoding="utf-8")),
                         json.loads(a.groups.read_text(encoding="utf-8")))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
