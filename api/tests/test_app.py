import pytest
from fastapi.testclient import TestClient

from ask_api.app import app
from ask_api.config import DEFAULT_PATH, load_config


def test_config_loads():
    config = load_config()
    assert config.knowledge.name == 'knowledge'
    assert config.knowledge.parent == config.models.parent
    assert config.limits.question_chars == 150
    assert config.limits.history_pairs == 5


def test_misspelt_limit_fails(tmp_path):
    path = tmp_path / 'config.yaml'
    text = DEFAULT_PATH.read_text(encoding='utf-8')
    path.write_text(text.replace('guard_strikes:', 'guard_strike:'), encoding='utf-8')
    with pytest.raises(TypeError, match='guard_strike'):
        load_config(path)


def test_health_and_no_docs():
    with TestClient(app) as client:
        assert client.get('/api/health').json() == {'status': 'ok'}
        assert client.get('/docs').status_code == 404
        assert client.get('/openapi.json').status_code == 404
