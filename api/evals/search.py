"""search: knowledge/eval.yaml -> hit rate of section search per language, and score ranges.

Runs in memory, without Qdrant, so another model can be compared without reindexing:
    uv run python evals/search.py --model sentence-transformers/paraphrase-multilingual-mpnet-base-v2
"""

import argparse
import statistics
from pathlib import Path

import numpy as np
import yaml

from ask_api.config import load_config
from ask_api.embeddings import load_encoder
from ask_api.knowledge import load_sections


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--model')
    parser.add_argument('--cache', type=Path, help='model cache, if not models/')
    args = parser.parse_args()

    config = load_config()
    name = args.model or config.embedding_model
    encoder = load_encoder(name, args.cache or config.models)
    sections = load_sections(config.knowledge)
    with (config.knowledge / 'eval.yaml').open(encoding='utf-8') as f:
        cases = yaml.safe_load(f)

    keys = [s.key for s in sections]
    owners = [s.key for s in sections for _ in s.pieces]
    vectors = unit(np.array(encoder.passages([p for s in sections for p in s.pieces])))
    k = config.search_sections

    print(f'{name}, {len(sections)} sections, {len(owners)} pieces, top {k}\n')
    print(f'{"":9}{"hit@1":>7}{"hit@k":>7}{"MRR":>7}')
    right_scores, misses = [], []
    for lang, items in cases.items():
        if lang == 'offtopic':
            continue
        hits1 = hitsk = rr = 0
        for item in items:
            ranked = rank(encoder.query(item['q']), vectors, owners)
            expected = resolve(item['expect'], keys)
            place = next((i for i, (key, _) in enumerate(ranked) if key in expected), None)
            if place is not None:
                hits1 += place == 0
                hitsk += place < k
                rr += 1 / (place + 1)
                right_scores.append(ranked[place][1])
            if place is None or place >= k:
                misses.append((lang, item['q'], ranked[:k]))
        n = len(items)
        print(f'{lang:9}{hits1 / n:7.0%}{hitsk / n:7.0%}{rr / n:7.2f}')

    off_scores = [rank(encoder.query(q), vectors, owners)[0][1] for q in cases.get('offtopic', [])]
    print(f'\nbest score, right section: min {min(right_scores):.3f}  median {statistics.median(right_scores):.3f}')
    if off_scores:
        print(f'best score, off-topic:     max {max(off_scores):.3f}  median {statistics.median(off_scores):.3f}')
    for lang, q, top in misses:
        print(f'\nmiss [{lang}] {q}')
        for key, score in top:
            print(f'  {score:.3f} {key}')


def unit(v: np.ndarray) -> np.ndarray:
    # cosine, as in Qdrant: not every model returns normalized vectors
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def rank(query: list[float], vectors: np.ndarray, owners: list[str]) -> list[tuple[str, float]]:
    best = {}
    for owner, score in zip(owners, vectors @ unit(np.array(query))):
        best[owner] = max(best.get(owner, -1.0), float(score))
    return sorted(best.items(), key=lambda kv: kv[1], reverse=True)


def resolve(prefixes: list[str], keys: list[str]) -> set[str]:
    # 'experience#B2B' instead of the whole heading with dates
    found = set()
    for prefix in prefixes:
        matched = {key for key in keys if key.startswith(prefix)}
        if not matched:
            raise ValueError(f'eval.yaml: no section starts with {prefix!r}')
        found |= matched
    return found


if __name__ == '__main__':
    main()
