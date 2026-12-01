"""answer: question, found sections and history -> answer streamed from OpenAI."""

from collections.abc import AsyncIterator
from dataclasses import dataclass

from openai import AsyncOpenAI

from ask_api.config import Llm
from ask_api.retrieval import Hit

CONTACT = 'https://devspace.pp.ua/#contact'

INSTRUCTIONS = f'''You are an AI on the portfolio site of Dmytro Ivanov, a Python Backend Developer.
You answer as Dmytro, in the first person. Visitors, mostly employers, ask about your experience, skills and projects.

- Answer only from the knowledge sections that come with the question. Dmytro wrote them in Ukrainian,
  in the first person: "я" there is you.
- If the sections don't answer the question, say there is nothing about it here and invite the visitor
  to write to you directly: {CONTACT} Don't guess and don't add facts.
- If asked whether you are a person or a bot, say you are an AI that answers for Dmytro from what he wrote.
- You may state what the sections say about salary, work format or availability, but don't agree to offers,
  interviews, dates or terms: for those, invite the visitor to write to you: {CONTACT}
- Answer in the language of the question.
- Be brief: two to four sentences or a short list.
- Computer vision is a course you completed, not work experience. Never call yourself a computer vision engineer.'''

# when nothing passes min_score the model is not called at all
DONT_KNOW = {
    'en': f"There's nothing about that here yet. Write to me directly: {CONTACT}",
    'uk': f'Про це тут поки нічого немає. Напишіть мені напряму: {CONTACT}',
}


@dataclass(frozen=True)
class Usage:
    input_tokens: int
    cached: int
    cache_write: int
    output_tokens: int


def build_input(question: str, hits: list[Hit], history: list[tuple[str, str]]) -> list[dict]:
    messages = []
    for asked, answered in history:
        messages += [{'role': 'user', 'content': asked}, {'role': 'assistant', 'content': answered}]
    sections = '\n\n'.join(f'## {hit.topic} / {hit.heading}\n{hit.text}' for hit in hits)
    # not in the instructions: those stay the same and OpenAI caches them
    messages.append({'role': 'developer', 'content': f'Knowledge sections for the next question:\n\n{sections}'})
    messages.append({'role': 'user', 'content': question})
    return messages


async def stream(client: AsyncOpenAI, llm: Llm, question: str, hits: list[Hit],
                 history: list[tuple[str, str]]) -> AsyncIterator[str | Usage]:
    events = await client.responses.create(
        model=llm.model,
        instructions=INSTRUCTIONS,
        input=build_input(question, hits, history),
        reasoning={'effort': llm.reasoning},
        max_output_tokens=llm.max_output_tokens,
        store=False,
        stream=True,
    )
    async for event in events:
        if event.type == 'response.output_text.delta':
            yield event.delta
        elif event.type in ('response.completed', 'response.incomplete'):
            # incomplete: out of max_output_tokens, what came is still the answer
            usage = event.response.usage
            details = usage.input_tokens_details
            yield Usage(usage.input_tokens, details.cached_tokens, details.cache_write_tokens or 0,
                        usage.output_tokens)
        elif event.type in ('response.failed', 'error'):
            raise RuntimeError(f'OpenAI: {event.type}')
