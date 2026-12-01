import type { Page, Route } from '@playwright/test';

export interface Api {
  sessions: number; // POST /api/session calls
  asked: string[];
}

type Answer = (question: string) => { status?: number; events?: [string, unknown][]; detail?: string };

// what the API would send: no session yet, a session for any token, and the answer the test gives
export async function mockApi(page: Page, answer: Answer, history: { question: string; answer: string }[] | null = null) {
  const api: Api = { sessions: 0, asked: [] };
  let left = 20 - (history?.length ?? 0);
  await page.route('https://challenges.cloudflare.com/turnstile/v0/api.js*', (route) =>
    route.fulfill({
      contentType: 'text/javascript',
      body: "window.turnstile = { render(el, o) { setTimeout(() => o.callback('human')); return 'w'; }, remove() {} };",
    }),
  );
  await page.route('/api/session', async (route: Route) => {
    if (route.request().method() === 'POST') {
      api.sessions += 1;
      left = 20;
      return route.fulfill({ json: { questions_left: left, history: [] } });
    }
    if (!history) return route.fulfill({ status: 204 });
    return route.fulfill({ json: { questions_left: left, history } });
  });
  await page.route('/api/ask', async (route: Route) => {
    const { question } = route.request().postDataJSON() as { question: string };
    api.asked.push(question);
    const reply = answer(question);
    if (reply.detail) return route.fulfill({ status: reply.status ?? 400, json: { detail: reply.detail } });
    left -= 1;
    const events = [...(reply.events ?? []), ['done', { questions_left: left }]];
    const body = events.map(([event, data]) => `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`).join('');
    return route.fulfill({ contentType: 'text/event-stream', body });
  });
  return api;
}

export const SOURCES = [{ topic: 'Досвід роботи', heading: 'Місце роботи' }];

export function answered(text: string): ReturnType<Answer> {
  return { events: [['sources', SOURCES], ...text.split(' ').map((w, i): [string, unknown] => ['delta', (i ? ' ' : '') + w])] };
}
