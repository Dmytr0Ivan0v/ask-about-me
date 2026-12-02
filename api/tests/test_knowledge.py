from types import SimpleNamespace

import pytest

from ask_api.knowledge import load_sections, parse, render

EXPERIENCE = '''# Досвід роботи

## Місце роботи

З травня 2023 року працюю Python Backend Developer.

## Бот для Discord

Система підписок.

Що я зробив:
- Розробив реєстрацію.
- Додав нагадування.

Стек: Django, Celery.
'''


def test_sections_and_pieces(tmp_path):
    path = tmp_path / 'experience.md'
    path.write_text(EXPERIENCE, encoding='utf-8')
    first, bot = parse(path)

    assert first.key == 'experience#Місце роботи'
    assert first.topic == 'Досвід роботи'
    assert bot.text.startswith('Система підписок.') and bot.text.endswith('Стек: Django, Celery.')
    # list items become pieces of their own, the 'Що я зробив:' label is dropped
    assert bot.pieces == [
        'Досвід роботи. Бот для Discord\nСистема підписок.',
        'Досвід роботи. Бот для Discord\nРозробив реєстрацію.',
        'Досвід роботи. Бот для Discord\nДодав нагадування.',
        'Досвід роботи. Бот для Discord\nСтек: Django, Celery.',
    ]


def test_text_outside_sections_fails(tmp_path):
    path = tmp_path / 'profile.md'
    path.write_text('# Профіль\n\nзабутий абзац\n\n## Хто я\n\nТекст.\n', encoding='utf-8')
    with pytest.raises(ValueError, match='profile.md:3'):
        parse(path)


def test_missing_title_fails(tmp_path):
    (tmp_path / 'skills.md').write_text('## Мова\n\nPython.\n', encoding='utf-8')
    with pytest.raises(ValueError, match='skills.md'):
        load_sections(tmp_path)


def test_eval_file_is_not_a_section(tmp_path):
    (tmp_path / 'skills.md').write_text('# Навички\n\n## Мова\n\nPython.\n', encoding='utf-8')
    (tmp_path / 'eval.yaml').write_text('uk: []\n', encoding='utf-8')
    assert [s.key for s in load_sections(tmp_path)] == ['skills#Мова']


def test_export_reads_back_the_same(tmp_path):
    source = tmp_path / 'experience.md'
    source.write_text(EXPERIENCE, encoding='utf-8')
    sections = parse(source)
    rows = [SimpleNamespace(heading=s.heading, text=s.text) for s in sections]

    exported = tmp_path / 'out' / 'experience.md'
    exported.parent.mkdir()
    exported.write_text(render('Досвід роботи', rows), encoding='utf-8')
    assert parse(exported) == sections
