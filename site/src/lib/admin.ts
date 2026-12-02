// The admin API under /admin/api. Cloudflare Access signs the requests; when its session ends,
// the API answers with a redirect to the login page, which fetch cannot follow.

export interface Entry {
  id: number;
  asked_at: string;
  session: string;
  lang: string;
  question: string;
  search_query: string | null;
  answer: string;
  top_score: number | null;
  verdict: string;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
}

export interface Page {
  entries: Entry[];
  next: number | null;
}

export interface DayTotals {
  day: string;
  questions: number;
  sessions: number;
  verdicts: Record<string, number>;
  cost_usd: number;
}

export interface Stats {
  days: DayTotals[];
  scores: [number, number][];
  now: {
    spent_today: number;
    daily_budget: number;
    spent_month: number;
    monthly_limit: number;
    open_sessions: number;
    closed_sessions: number;
  };
}

export interface Filter {
  verdicts: string[];
  lang: string;
  text: string;
  since: string;
  until: string;
}

// what the charts and the filter group together; the API keeps the verdicts apart
export const GROUPS = [
  { name: 'answered', tone: 'ok', verdicts: ['answered'] },
  { name: 'not found', tone: 'miss', verdicts: ['no_sections'] },
  { name: 'off-topic', tone: 'off', verdicts: ['offtopic'] },
  { name: 'attacks', tone: 'bad', verdicts: ['markup', 'moderation', 'attack', 'leak'] },
] as const;

export class SignedOut extends Error {}

async function call(path: string, init: RequestInit = {}): Promise<Response> {
  const response = await fetch(`/admin/api/${path}`, { ...init, redirect: 'manual' });
  if (response.type === 'opaqueredirect' || response.status === 401 || response.status === 403) throw new SignedOut();
  if (!response.ok) throw new Error(`${init.method ?? 'GET'} ${path}: ${response.status}`);
  return response;
}

export async function loadStats(days: number): Promise<Stats> {
  return (await call(`stats?days=${days}`)).json();
}

export async function loadQuestions(filter: Filter, before: number | null): Promise<Page> {
  const query = new URLSearchParams();
  for (const v of filter.verdicts) query.append('verdict', v);
  for (const key of ['lang', 'text', 'since', 'until'] as const) if (filter[key]) query.set(key, filter[key]);
  if (before !== null) query.set('before', String(before));
  return (await call(`questions?${query}`)).json();
}

export async function loadConversation(session: string): Promise<Entry[]> {
  return (await call(`sessions/${encodeURIComponent(session)}`)).json();
}

export async function removeQuestion(id: number): Promise<void> {
  await call(`questions/${id}`, { method: 'DELETE' });
}

export function inGroup(day: DayTotals, verdicts: readonly string[]): number {
  return verdicts.reduce((sum, v) => sum + (day.verdicts[v] ?? 0), 0);
}

// cents hide what a question costs: a few hundredths of a cent
export function usd(value: number): string {
  return `$${value >= 1 ? value.toFixed(2) : value.toFixed(4)}`;
}

export function when(iso: string): string {
  // Swedish dates read as 2026-12-02 14:05
  return new Date(iso).toLocaleString('sv-SE', { dateStyle: 'short', timeStyle: 'short' });
}
