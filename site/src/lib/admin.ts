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
  gap: Gap;
}

// open: the knowledge base should answer it; closed: it does now
export type Gap = 'open' | 'closed' | null;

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
    open_gaps: number;
  };
}

export interface Filter {
  verdicts: string[];
  gap: '' | 'open' | 'closed';
  lang: string;
  text: string;
  since: string;
  until: string;
}

// what the charts and the filter group together; the API keeps the verdicts apart
export const GROUPS = [
  { name: 'answered', tone: 'ok', verdicts: ['answered'] },
  { name: 'not found', tone: 'miss', verdicts: ['no_sections', 'not_found'] },
  { name: 'off-topic', tone: 'off', verdicts: ['offtopic'] },
  { name: 'attacks', tone: 'bad', verdicts: ['markup', 'moderation', 'attack', 'leak'] },
] as const;

export interface Section {
  id: number;
  heading: string;
  text: string;
  pieces: number; // lines it is searched by
  updated_at: string;
}

export interface Topic {
  key: string;
  title: string;
  sections: Section[];
}

export interface Version {
  id: number;
  section_id: number;
  topic: string;
  heading: string;
  text: string;
  deleted: boolean;
  saved_at: string;
}

export interface Found {
  hits: { section: string; piece: string; score: number }[];
  sent: number; // this many best go to the model,
  min_score: number; // if they score at least this
}

// the question asked again from the admin
export interface Retried {
  verdict: string;
  answer: string;
  search_query: string | null;
  top_score: number | null;
  cost_usd: number;
}

export interface Draft {
  id: number | null; // null for a new section
  topic: string;
  heading: string;
  text: string;
}

export class SignedOut extends Error {}

// 409 for a heading or topic key in use, 422 for a field the API refused
export class Refused extends Error {
  constructor(readonly status: number) {
    super(`refused with ${status}`);
  }
}

async function call(path: string, init: RequestInit = {}): Promise<Response> {
  const response = await fetch(`/admin/api/${path}`, { ...init, redirect: 'manual' });
  if (response.type === 'opaqueredirect' || response.status === 401 || response.status === 403) throw new SignedOut();
  if (response.status === 409 || response.status === 422) throw new Refused(response.status);
  if (!response.ok) throw new Error(`${init.method ?? 'GET'} ${path}: ${response.status}`);
  return response;
}

function send(method: string, body: unknown): RequestInit {
  return { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) };
}

export async function loadStats(days: number): Promise<Stats> {
  return (await call(`stats?days=${days}`)).json();
}

export async function loadQuestions(filter: Filter, before: number | null): Promise<Page> {
  const query = new URLSearchParams();
  for (const v of filter.verdicts) query.append('verdict', v);
  for (const key of ['gap', 'lang', 'text', 'since', 'until'] as const) if (filter[key]) query.set(key, filter[key]);
  if (before !== null) query.set('before', String(before));
  return (await call(`questions?${query}`)).json();
}

export async function loadConversation(session: string): Promise<Entry[]> {
  return (await call(`sessions/${encodeURIComponent(session)}`)).json();
}

export async function removeQuestion(id: number): Promise<void> {
  await call(`questions/${id}`, { method: 'DELETE' });
}

export async function loadQuestion(id: number): Promise<Entry> {
  return (await call(`questions/${id}`)).json();
}

export async function markGap(id: number, gap: Gap): Promise<void> {
  await call(`questions/${id}/gap`, send('PUT', { gap }));
}

// a live answer from the daily budget; it doesn't go to the journal
export async function retry(id: number): Promise<Retried> {
  return (await call(`questions/${id}/retry`, { method: 'POST' })).json();
}

export async function loadKnowledge(): Promise<Topic[]> {
  return (await call('knowledge')).json();
}

export async function addTopic(key: string, title: string): Promise<void> {
  await call('knowledge/topics', send('POST', { key, title }));
}

export async function retitle(key: string, title: string): Promise<void> {
  await call(`knowledge/topics/${encodeURIComponent(key)}`, send('PUT', { title }));
}

// returns the section id, new or the same
export async function saveSection(draft: Draft): Promise<number> {
  const body = { topic: draft.topic, heading: draft.heading, text: draft.text };
  const response =
    draft.id === null
      ? await call('knowledge/sections', send('POST', body))
      : await call(`knowledge/sections/${draft.id}`, send('PUT', body));
  return ((await response.json()) as { id: number }).id;
}

export async function removeSection(id: number): Promise<void> {
  await call(`knowledge/sections/${id}`, { method: 'DELETE' });
}

export async function loadVersions(section: number | null, deleted = false): Promise<Version[]> {
  const query = new URLSearchParams();
  if (section !== null) query.set('section', String(section));
  if (deleted) query.set('deleted', 'true');
  return (await call(`knowledge/versions?${query}`)).json();
}

export async function search(query: string): Promise<Found> {
  return (await call('search', send('POST', { query }))).json();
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
