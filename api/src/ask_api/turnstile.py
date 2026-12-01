"""turnstile: widget token -> whether Cloudflare takes the visitor for a person."""

import httpx2

VERIFY_URL = 'https://challenges.cloudflare.com/turnstile/v0/siteverify'


async def verify(http: httpx2.AsyncClient, secret: str, token: str, ip: str) -> bool:
    response = await http.post(VERIFY_URL, data={'secret': secret, 'response': token, 'remoteip': ip}, timeout=5)
    response.raise_for_status()
    return response.json().get('success') is True
