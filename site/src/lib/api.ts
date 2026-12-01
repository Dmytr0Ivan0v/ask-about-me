// The assistant API under /api; the session is an httpOnly cookie the browser sends by itself.
import { messages } from './sse';

export interface Source {
  topic: string;
  heading: string;
}

export interface Session {
  questions_left: number;
  history: { question: string; answer: string }[];
}

export type AskEvent =
  | { event: 'sources'; data: Source[] }
  | { event: 'delta'; data: string }
  | { event: 'replace'; data: string } // a leaked answer: the text so far is dropped
  | { event: 'done'; data: { questions_left: number } };

// the code is the API's detail, 'rate' for the nginx limit or 'server' for anything else
export class ApiError extends Error {
  constructor(readonly code: string) {
    super(code);
  }
}

async function fail(response: Response): Promise<never> {
  let code = response.status === 429 ? 'rate' : 'server';
  if (response.headers.get('content-type')?.includes('application/json')) {
    const body: unknown = await response.json();
    const detail = (body as { detail?: unknown }).detail;
    if (typeof detail === 'string') code = detail;
  }
  throw new ApiError(code);
}

export async function loadSession(): Promise<Session | null> {
  const response = await fetch('/api/session');
  if (response.status === 204) return null;
  if (!response.ok) return fail(response);
  return response.json();
}

export async function startSession(turnstile: string): Promise<Session> {
  const response = await fetch('/api/session', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ turnstile }),
  });
  if (!response.ok) return fail(response);
  return response.json();
}

export async function* ask(question: string, lang: string): AsyncGenerator<AskEvent> {
  const response = await fetch('/api/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
    body: JSON.stringify({ question, lang }),
  });
  if (!response.ok || !response.body) return fail(response);
  for await (const m of messages(response.body)) {
    yield { event: m.event, data: JSON.parse(m.data) } as AskEvent;
  }
}
