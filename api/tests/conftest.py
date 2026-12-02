import time
from types import SimpleNamespace

import fakeredis
import httpx2
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from ask_api import access, guard
from ask_api import app as app_module
from ask_api.config import load_config
from ask_api.retrieval import Hit

HIT = Hit('experience#Місце роботи', 'Досвід роботи', 'Місце роботи', 'Працюю в BeFund.',
          'Досвід роботи. Місце роботи\nПрацюю в BeFund.', 0.82)


def usage(fresh, cached, output):
    return SimpleNamespace(input_tokens=fresh + cached, output_tokens=output,
                           input_tokens_details=SimpleNamespace(cached_tokens=cached, cache_write_tokens=0))


class FakeStream:
    def __init__(self, parts):
        self.parts = parts

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        pass

    async def __aiter__(self):
        for part in self.parts:
            yield SimpleNamespace(type='response.output_text.delta', delta=part)
        yield SimpleNamespace(type='response.completed', response=SimpleNamespace(usage=usage(2000, 1000, 100)))


class FakeOpenAI:
    def __init__(self):
        self.answers, self.triages = [], []
        # what the next calls return; tests change these
        self.flagged, self.verdict, self.query = False, 'about_me', None
        self.parts = ['I work ', 'at BeFund.']
        self.responses = SimpleNamespace(create=self.answer, parse=self.triage)
        self.moderations = SimpleNamespace(create=self.moderate)

    async def answer(self, **kwargs):
        self.answers.append(kwargs)
        return FakeStream(self.parts)

    async def triage(self, **kwargs):
        self.triages.append(kwargs)
        question = kwargs['input'].split('<question>\n')[1].split('\n</question>')[0]
        parsed = guard.Triage(verdict=self.verdict, query=self.query or question)
        return SimpleNamespace(output_parsed=parsed, usage=usage(500, 0, 20))

    async def moderate(self, **kwargs):
        return SimpleNamespace(results=[SimpleNamespace(flagged=self.flagged)])


TEAM = 'https://team.cloudflareaccess.com'
AUD = 'admin-aud'
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def sign():
    # a token as Access would put it into Cf-Access-Jwt-Assertion; claims and key can be spoilt
    def token(key=KEY, kid='k1', **claims) -> str:
        claims = {'iss': TEAM, 'aud': [AUD], 'exp': int(time.time()) + 60, 'email': 'owner@example.com', **claims}
        return jwt.encode(claims, key, algorithm='RS256', headers={'kid': kid})
    return token


def outside(request):
    # Turnstile's siteverify and the Access keys
    if request.url.path == '/cdn-cgi/access/certs':
        public = jwt.algorithms.RSAAlgorithm.to_jwk(KEY.public_key(), as_dict=True)
        return httpx2.Response(200, json={'keys': [{**public, 'kid': 'k1', 'alg': 'RS256', 'use': 'sig'}]})
    token = dict(httpx2.QueryParams(request.content.decode()))['response']
    return httpx2.Response(200, json={'success': token == 'human'})


@pytest.fixture
def env(monkeypatch):
    # the search stub finds nothing for 'junk', so it needs to see the question
    encoder = SimpleNamespace(last='')

    def query(text):
        encoder.last = text
        return [0.0] * 384

    async def search(client, collection, vector, limit, min_score):
        return [] if encoder.last == 'junk' else [HIT]

    encoder.query = query
    res = app_module.Resources(
        config=load_config(),
        encoder=encoder,
        qdrant=None,
        redis=fakeredis.FakeAsyncRedis(decode_responses=True),
        db=SimpleNamespace(rows=[]),
        openai=FakeOpenAI(),
        http=httpx2.AsyncClient(transport=httpx2.MockTransport(outside)),
        ip_salt='salt',
        turnstile_secret='secret',
        access=access.Access(TEAM, AUD),
    )

    async def opened(config):
        return res

    async def closed(res):
        pass

    async def write(engine, question):
        engine.rows.append(question)

    async def nothing(*args):
        pass

    monkeypatch.setattr(app_module, 'open_resources', opened)
    monkeypatch.setattr(app_module, 'close_resources', closed)
    monkeypatch.setattr(app_module.retrieval, 'search', search)
    monkeypatch.setattr(app_module.journal, 'write', write)
    monkeypatch.setattr(app_module.journal, 'purge', nothing)
    monkeypatch.setattr(app_module.stats, 'roll_up', nothing)
    # the cookie is Secure, so the client has to speak https
    with TestClient(app_module.app, base_url='https://testserver') as client:
        yield client, res


