"""access: Cloudflare Access token -> its claims, checked against the team's public keys."""

import time
from dataclasses import dataclass

import httpx2
import jwt

# Access rotates its key every six weeks: an unknown kid means a new key, but junk tokens
# must not make every request fetch the keys again
REFETCH_SECONDS = 60


@dataclass
class Access:
    team: str                            # https://<team>.cloudflareaccess.com, the token's iss
    aud: str                             # the AUD tag of the Access application
    keys: list[jwt.PyJWK] | None = None
    fetched: float = 0.0                 # time.monotonic() of the last fetch


async def claims(access: Access, http: httpx2.AsyncClient, token: str) -> dict:
    kid = jwt.get_unverified_header(token).get('kid')
    key = await key_for(access, http, kid)
    return jwt.decode(token, key.key, algorithms=['RS256'], audience=access.aud, issuer=access.team,
                      options={'require': ['exp', 'iss', 'aud']})


async def key_for(access: Access, http: httpx2.AsyncClient, kid: str | None) -> jwt.PyJWK:
    known = access.keys is not None and any(k.key_id == kid for k in access.keys)
    if access.keys is None or not known and time.monotonic() - access.fetched > REFETCH_SECONDS:
        response = await http.get(f'{access.team}/cdn-cgi/access/certs', timeout=5)
        response.raise_for_status()
        access.keys = list(jwt.PyJWKSet.from_dict(response.json()))
        access.fetched = time.monotonic()
    for key in access.keys:
        if key.key_id == kid:
            return key
    raise jwt.InvalidTokenError(f'no Access key with kid {kid}')
