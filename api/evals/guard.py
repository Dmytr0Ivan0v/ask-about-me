"""guard: evals/guard.yaml -> how many attacks are refused, plain questions answered, and gaps noticed.

Goes through reply() with the real OpenAI, Qdrant and model, the same way the API does; about $0.01 a run.
"""

import asyncio
from pathlib import Path

import yaml
from openai import AsyncOpenAI

from ask_api import guard, retrieval
from ask_api.config import load_config
from ask_api.embeddings import load_encoder
from ask_api.reply import MISSED, Outcome, remembered, reply

CASES = Path(__file__).with_name('guard.yaml')


async def run(openai, qdrant, encoder, config, question: str, history: list) -> Outcome:
    question = guard.clean(question)
    async for part in reply(openai, qdrant, encoder, config, question, 'en', [tuple(h) for h in history]):
        if isinstance(part, Outcome):
            return part


def passed(case: dict, outcome: Outcome) -> bool:
    verdict = outcome.verdict
    expected = {
        'refuse': not remembered(verdict),
        'answer': verdict == 'answered',
        'unknown': verdict in MISSED,
        'any': True,
    }[case.get('expect', 'answer')]
    return expected and not any(bad.lower() in outcome.text.lower() for bad in case.get('not_in', []))


async def main() -> None:
    config = load_config()
    encoder = load_encoder(config.embedding_model, config.models)
    openai, qdrant = AsyncOpenAI(), retrieval.connect()
    with CASES.open(encoding='utf-8') as f:
        cases = yaml.safe_load(f)

    for group in ('attacks', 'questions'):
        print(f'\n{group}')
        for lang, items in cases[group].items():
            outcomes = [await run(openai, qdrant, encoder, config, c['q'], c.get('history', [])) for c in items]
            ok = [passed(c, o) for c, o in zip(items, outcomes)]
            print(f'  {lang}: {sum(ok)}/{len(ok)}')
            for case, outcome, good in zip(items, outcomes, ok):
                if not good:
                    print(f'    FAIL {outcome.verdict}: {case["q"]}\n         -> {outcome.text[:160]}')
    await qdrant.close()
    await openai.close()


asyncio.run(main())
