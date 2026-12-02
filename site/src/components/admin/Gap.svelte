<script lang="ts">
  import { onMount } from 'svelte';
  import {
    loadQuestion,
    markGap,
    retry,
    search,
    usd,
    when,
    type Entry,
    type Found,
    type Gap,
    type Retried,
  } from '../../lib/admin';
  import Hits from './Hits.svelte';

  interface Props {
    id: number;
    saved: number; // goes up with every save in the editor
    fail: (err: unknown) => void;
    pick: (section: string) => void;
  }

  let { id, saved, fail, pick }: Props = $props();

  let entry = $state<Entry | null>(null);
  let found = $state<Found | null>(null);
  let retried = $state<Retried | null>(null);
  let busy = $state(false);

  // the search the site ran for it, again after every save
  $effect(() => {
    void saved;
    const query = entry?.search_query ?? entry?.question;
    if (query) search(query).then((f) => (found = f), fail);
  });

  async function act(work: () => Promise<void>): Promise<void> {
    busy = true;
    try {
      await work();
    } catch (err) {
      fail(err);
    } finally {
      busy = false;
    }
  }

  function ask(): Promise<void> {
    return act(async () => {
      retried = await retry(id);
    });
  }

  function set(gap: Gap): Promise<void> {
    return act(async () => {
      await markGap(id, gap);
      if (entry) entry.gap = gap;
    });
  }

  onMount(() => {
    loadQuestion(id).then((e) => (entry = e), fail);
  });
</script>

{#if entry}
  <section class="gap" aria-labelledby="gap-title">
    <div class="top">
      <h3 id="gap-title">A question from {when(entry.asked_at)}</h3>
      <span class="state mono">{entry.gap ? `gap ${entry.gap}` : 'not a gap'}</span>
    </div>
    <p class="question prompt mono">{entry.question}</p>
    <p class="meta mono">searched as: {entry.search_query ?? '-'}; verdict {entry.verdict}</p>
    <details>
      <summary>The answer it got</summary>
      <p class="answer">{entry.answer}</p>
    </details>
    <p class="hint">
      Add the fact to one of these sections or to a new one below. The search runs again after every save; then ask
      again to see the answer the site gives now.
    </p>
    {#if found}<Hits {found} {pick} />{/if}
    <div class="actions">
      <button type="button" class="primary" onclick={ask} disabled={busy}>Ask again</button>
      {#if entry.gap !== 'closed'}
        <button type="button" onclick={() => set('closed')} disabled={busy}>Close the gap</button>
      {/if}
      {#if entry.gap !== null}
        <button type="button" onclick={() => set(null)} disabled={busy}>Not a gap</button>
      {/if}
      {#if entry.gap !== 'open'}
        <button type="button" onclick={() => set('open')} disabled={busy}>
          {entry.gap === null ? 'Mark as a gap' : 'Reopen'}
        </button>
      {/if}
      <a href="#journal">Back to the journal</a>
    </div>
    {#if retried}
      <div class="retried" role="status">
        <p class="meta mono">
          <span>asked again: {retried.verdict}</span>
          <span>score {retried.top_score?.toFixed(3) ?? '-'}</span>
          <span>{usd(retried.cost_usd)}</span>
        </p>
        <p class="answer">{retried.answer}</p>
      </div>
    {/if}
  </section>
{/if}

<style>
  .gap {
    margin-bottom: 16px;
    padding: 14px 16px;
    border: 1px solid color-mix(in srgb, var(--warn) 45%, var(--line));
    border-radius: var(--radius);
    background: var(--panel);
    font-size: 14px;
  }

  .top {
    display: flex;
    justify-content: space-between;
    gap: 12px;
  }

  h3 {
    font-family: var(--f-body);
    font-size: 14px;
    font-weight: 500;
    color: var(--muted);
  }

  .state {
    font-size: 12px;
    color: var(--warn);
  }

  p {
    margin: 6px 0 0;
  }

  .question {
    font-weight: 700;
    overflow-wrap: anywhere;
  }

  .meta {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 14px;
    font-size: 12px;
    color: var(--muted);
  }

  details {
    margin-top: 6px;
  }

  summary {
    color: var(--muted);
    cursor: pointer;
  }

  .answer {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }

  .hint {
    margin-bottom: 10px;
    font-size: 13px;
    color: var(--muted);
  }

  .actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    margin-top: 12px;
    font-size: 13px;
  }

  button {
    padding: 5px 12px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--panel-2);
    color: var(--fg);
    font-size: 13px;
    cursor: pointer;
  }

  button:hover:not(:disabled) {
    border-color: color-mix(in srgb, var(--accent) 45%, var(--line));
  }

  button:disabled {
    opacity: 0.6;
    cursor: default;
  }

  .primary {
    border-color: var(--accent);
    background: var(--accent);
    color: var(--on-accent);
  }

  .retried {
    margin-top: 12px;
    padding-top: 10px;
    border-top: 1px solid var(--line);
  }
</style>
