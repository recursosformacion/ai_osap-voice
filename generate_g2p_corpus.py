"""Generate the four real-score G2P review extracts in one command."""
import argparse
import json
from pathlib import Path

from extract_score import extract
from prepare_lyrics import prepare
from corpus_g2p import build_corpus
from lexical_review_report import build_review_report

OVERRIDES_FILE = Path(__file__).with_name("pronunciation_overrides.json")


def generate(score: Path, out: Path) -> dict:
    """Build a full-score corpus for both vocal parts and all four lyric numbers."""
    out.mkdir(parents=True, exist_ok=True)
    overrides = (
        json.loads(OVERRIDES_FILE.read_text(encoding="utf-8"))
        if OVERRIDES_FILE.exists() else {}
    )
    documents = []
    # The score stores two Catalan and two English texts in lyric numbers 1–4.
    # Do not infer this mapping from the profile: the profile selects the default
    # text for the UI, while this evaluation deliberately covers every text.
    lyric_versions = (("ca", 1), ("en", 2), ("ca", 3), ("en", 4))
    for part in ("1", "2"):
        for language, lyric_number in lyric_versions:
            extracted = extract(
                score,
                part_choice=part,
                lyric_number=lyric_number,
                bpm=90,
                language=language,
            )
            prepared = prepare(extracted, overrides)
            documents.append(prepared)
            name = f"voz{part}-{language}-l{lyric_number}"
            for suffix, data in (("", extracted), ("-lyrics", prepared)):
                (out / f"{name}{suffix}.json").write_text(
                    json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    corpus = build_corpus(documents)
    (out / "g2p-review.json").write_text(
        json.dumps(corpus, ensure_ascii=False, indent=2), encoding="utf-8")
    lexical_queue = build_review_report(corpus)
    (out / "lexical-review-queue.json").write_text(
        json.dumps(lexical_queue, ensure_ascii=False, indent=2), encoding="utf-8")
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
