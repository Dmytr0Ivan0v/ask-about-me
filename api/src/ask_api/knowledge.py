"""knowledge: knowledge/*.md -> sections and the pieces they are searched by."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Section:
    key: str        # 'experience#Місце роботи'
    topic: str      # the file's '# ' title
    heading: str
    text: str

    @property
    def pieces(self) -> list[str]:
        # searched line by line; the titles give lines like 'Python.' some context
        lines = (line.strip().removeprefix('- ') for line in self.text.splitlines())
        return [f'{self.topic}. {self.heading}\n{line}' for line in lines if line and not line.endswith(':')]


def load_sections(folder: Path) -> list[Section]:
    files = sorted(folder.glob('*.md'))
    if not files:
        raise ValueError(f'no .md files in {folder}')
    return [section for path in files for section in parse(path)]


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
