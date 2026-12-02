"""knowledge: the knowledge base in PostgreSQL <-> markdown files, and the pieces a section is searched by."""

from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from ask_api import models


@dataclass(frozen=True)
class Section:
    key: str        # 'experience#Місце роботи'
    topic: str      # the topic title, the file's '# ' line
    heading: str
    text: str

    @property
    def pieces(self) -> list[str]:
        # searched line by line; the titles give lines like 'Python.' some context
        lines = (line.strip().removeprefix('- ') for line in self.text.splitlines())
        return [f'{self.topic}. {self.heading}\n{line}' for line in lines if line and not line.endswith(':')]


# a topic key, or a heading within a topic, that is in use already
class Taken(Exception):
    pass


def parse(path: Path) -> list[Section]:
    with path.open(encoding='utf-8') as f:
        lines = f.read().splitlines()
    if not lines or not lines[0].startswith('# '):
        raise ValueError(f'{path.name}: the first line must be a "# " title')
    topic = lines[0][2:].strip()

    sections, heading, body = [], None, []
    for number, line in enumerate(lines[1:], start=2):
        if line.startswith('## '):
            if heading:
                sections.append(Section(f'{path.stem}#{heading}', topic, heading, '\n'.join(body).strip()))
            heading, body = line[3:].strip(), []
        elif heading:
            body.append(line)
        elif line.strip():
            raise ValueError(f'{path.name}:{number}: text before the first "## " heading')
    if heading:
        sections.append(Section(f'{path.stem}#{heading}', topic, heading, '\n'.join(body).strip()))
    return sections


def load_sections(folder: Path) -> list[Section]:
    files = sorted(folder.glob('*.md'))
    if not files:
        raise ValueError(f'no .md files in {folder}')
    return [section for path in files for section in parse(path)]


def render(title: str, sections: list[models.Section]) -> str:
    # what parse reads back
    parts = [f'# {title}'] + [f'## {s.heading}\n\n{s.text}' for s in sections]
    return '\n\n'.join(parts) + '\n'


async def tree(engine: AsyncEngine) -> list[tuple[models.Topic, list[models.Section]]]:
    async with AsyncSession(engine) as session:
        topics = list(await session.scalars(select(models.Topic).order_by(models.Topic.position)))
        rows = list(await session.scalars(select(models.Section).order_by(models.Section.position)))
    return [(t, [s for s in rows if s.topic == t.key]) for t in topics]


async def sections(engine: AsyncEngine, topic: str | None = None) -> list[Section]:
    # the search units; for one topic when its title changes
    found = []
    for t, rows in await tree(engine):
        if topic is None or t.key == topic:
            found += [Section(s.key, t.title, s.heading, s.text) for s in rows]
    return found


async def seed(engine: AsyncEngine, folder: Path) -> int:
    # the first start: the markdown files become the base; after that the base is the source
    async with AsyncSession(engine) as session, session.begin():
        if await session.scalar(select(func.count()).select_from(models.Topic)):
            return 0
        found = load_sections(folder)
        keys = list(dict.fromkeys(s.key.split('#')[0] for s in found))
        titles = {s.key.split('#')[0]: s.topic for s in found}
        session.add_all(models.Topic(key=k, title=titles[k], position=i) for i, k in enumerate(keys))
        await session.flush()
        for i, s in enumerate(found):
            row = models.Section(topic=s.key.split('#')[0], heading=s.heading, text=s.text, position=i)
            session.add(row)
            await session.flush()
            session.add(version_of(row))
    return len(found)


def version_of(row: models.Section, deleted: bool = False) -> models.SectionVersion:
    return models.SectionVersion(section_id=row.id, topic=row.topic, heading=row.heading, text=row.text,
                                 deleted=deleted)


async def heading_taken(session: AsyncSession, topic: str, heading: str, own_id: int | None) -> bool:
    query = select(models.Section.id).where(models.Section.topic == topic, models.Section.heading == heading)
    found = await session.scalar(query)
    return found is not None and found != own_id


async def save(engine: AsyncEngine, section_id: int | None, topic: str, heading: str,
               text: str) -> tuple[int, str | None, str]:
    # (id, the key the section had, the key it has now); a new section goes to the end of its topic
    async with AsyncSession(engine) as session, session.begin():
        if not await session.get(models.Topic, topic):
            raise LookupError(f'no topic {topic}')
        if await heading_taken(session, topic, heading, section_id):
            raise Taken(f'{topic}#{heading}')
        if section_id is None:
            last = await session.scalar(select(func.max(models.Section.position)))
            row, old_key = models.Section(topic=topic, heading=heading, text=text, position=(last or 0) + 1), None
            session.add(row)
        else:
            row = await session.get(models.Section, section_id)
            if not row:
                raise LookupError(f'no section {section_id}')
            old_key = row.key
            row.topic, row.heading, row.text, row.updated_at = topic, heading, text, func.now()
        await session.flush()
        session.add(version_of(row))
        return row.id, old_key, row.key


async def remove(engine: AsyncEngine, section_id: int) -> str:
    async with AsyncSession(engine) as session, session.begin():
        row = await session.get(models.Section, section_id)
        if not row:
            raise LookupError(f'no section {section_id}')
        session.add(version_of(row, deleted=True))
        await session.delete(row)
        return row.key


async def add_topic(engine: AsyncEngine, key: str, title: str) -> None:
    async with AsyncSession(engine) as session, session.begin():
        if await session.get(models.Topic, key):
            raise Taken(key)
        last = await session.scalar(select(func.max(models.Topic.position)))
        session.add(models.Topic(key=key, title=title, position=(last or 0) + 1))


async def retitle(engine: AsyncEngine, key: str, title: str) -> None:
    async with AsyncSession(engine) as session, session.begin():
        topic = await session.get(models.Topic, key)
        if not topic:
            raise LookupError(f'no topic {key}')
        topic.title = title


async def versions(engine: AsyncEngine, section_id: int | None, deleted: bool,
                   limit: int) -> list[models.SectionVersion]:
    query = select(models.SectionVersion).order_by(models.SectionVersion.id.desc()).limit(limit)
    if section_id is not None:
        query = query.where(models.SectionVersion.section_id == section_id)
    if deleted:
        query = query.where(models.SectionVersion.deleted)
    async with AsyncSession(engine) as session:
        return list(await session.scalars(query))


async def export(engine: AsyncEngine) -> dict[str, str]:
    return {f'{t.key}.md': render(t.title, rows) for t, rows in await tree(engine)}
