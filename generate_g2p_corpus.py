"""Generate the four real-score G2P review extracts in one command."""
import argparse
import json
from pathlib import Path

from extract_score import extract
from prepare_lyrics import prepare
from corpus_g2p import build_corpus

OVERRIDES_FILE = Path(__file__).with_name("pronunciation_overrides.json")


def generate(score: Path, out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    overrides = (
        json.loads(OVERRIDES_FILE.read_text(encoding="utf-8"))
        if OVERRIDES_FILE.exists() else {}
    )
    documents = []
    for part, first in (("1", 1), ("2", 11)):
        for language, lyric in (("ca", 1), ("en", 2)):
            extracted = extract(score, part_choice=part, lyric_number=lyric,
                                bpm=90, first_measure=first, measure_count=8,
                                language=language)
            prepared = prepare(extracted, overrides)
            documents.append(prepared)
            name = f"voz{part}-{language}"
            for suffix, data in (("", extracted), ("-lyrics", prepared)):
                (out / f"{name}{suffix}.json").write_text(
                    json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    corpus = build_corpus(documents)
    (out / "g2p-review.json").write_text(
        json.dumps(corpus, ensure_ascii=False, indent=2), encoding="utf-8")
    return corpus


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score", type=Path,
                        default=Path(__file__).with_name("12 canço de la verge.musicxml"))
    parser.add_argument("--out", type=Path, default=Path("build/g2p"))
    args = parser.parse_args()
    corpus = generate(args.score, args.out)
    print(f"Generated {len(corpus['records'])} word records in {args.out}")


if __name__ == "__main__":
    main()
