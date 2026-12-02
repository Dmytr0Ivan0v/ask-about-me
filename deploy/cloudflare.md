# Cloudflare and OpenAI settings for ask.devspace.pp.ua

The zone `devspace.pp.ua` is shared with the portfolio and other projects: SSL/TLS (Full strict), security level, Bot Fight Mode and the one rate limit rule `zone flood` (100 requests per 10 seconds per IP) are set once for the whole zone. This file lists only what this host adds.

| Layer | Where | What it does |
|---|---|---|
| Cloudflare | edge | DDoS mitigation, bot checks, zone rate limit, TLS to the visitor |
| host nginx | server | accepts only Cloudflare addresses (`deploy/cloudflare.conf`, 403 otherwise), real visitor IP from `CF-Connecting-IP` |
| web container | Docker | `limit_req` per IP: pages 20/s, `/api` 5/s, `/api/ask` 10/min; methods, body and timeout limits, CSP (`deploy/nginx/site.conf`) |
| API | Docker | Turnstile on a new chat, 20 questions a chat, questions per IP per hour, daily budget in dollars, prompt injection guard |
| Cloudflare Access | edge | `/admin/` (page and `/admin/api/`) only for the owner; the API checks the Access token as well |

## DNS

- `ask` -> the server, proxied (orange cloud), like the other subdomains. A grey record would reveal the origin IP.

## Turnstile

- Turnstile > Add widget: hostname `ask.devspace.pp.ua`, widget mode Managed.
- Site key -> `TURNSTILE_SITE_KEY` (baked into the page at build time), secret key -> `TURNSTILE_SECRET` in `deploy/.env`.
- The page renders the widget with `appearance: interaction-only`: most visitors never see it.

## Access (admin)

- Zero Trust, Free plan: pick a team name; the team domain is `https://<team>.cloudflareaccess.com`.
- Integrations > Identity providers > Add > One-time PIN: a code by email, nothing else to set up.
- Access controls > Applications > Add > Self-hosted: hostname `ask.devspace.pp.ua`, path `admin/*`, One-time PIN as the only login method. Policy: Allow, Include > Emails > the owner's address.
- The application's AUD tag (Additional settings) -> `ACCESS_AUD`, the team domain -> `ACCESS_TEAM_DOMAIN` in `deploy/.env`. The API won't start without them.
- After the deploy: `/` opens without a login, `/admin/` asks for the code, and `curl -i https://ask.devspace.pp.ua/admin/api/stats` gets a redirect to the login page, never JSON.

## Speed and caching

- Rocket Loader off: it rewrites script tags, and the CSP only allows hashed inline scripts.
- `/api/` responses carry `Cache-Control: no-store`, so the zone's cache rules leave them alone. The answer is a stream (`text/event-stream`), which Cloudflare passes through as it comes.

## OpenAI key

- A separate project for this site with its own key; the key is limited to the models in `api/config.yaml` (answer and triage model, moderation).
- Project spend limit with hard enforcement as the last line. It is applied with a delay, so the real cap is `limits.daily_budget_usd` in `api/config.yaml`, counted by the API itself.
