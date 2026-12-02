<script lang="ts">
  import { onMount } from 'svelte';
  import {
    GROUPS,
    loadConversation,
    loadQuestions,
    markGap,
    removeQuestion,
    usd,
    when,
    type Entry,
    type Filter,
    type Gap,
  } from '../../lib/admin';

  interface Props {
    fail: (err: unknown) => void;
    focus: string | null; // 'gaps' starts with the open gaps
  }

  let { fail, focus }: Props = $props();

  const TONES = new Map<string, string>(GROUPS.flatMap((g) => g.verdicts.map((v) => [v, g.tone])));
  const EMPTY: Filter = { verdicts: [], gap: '', lang: '', text: '', since: '', until: '' };

  let groups = $state<string[]>([]);
  let draft = $state<Filter>({ ...EMPTY });
  let entries = $state<Entry[]>([]);
  let next = $state<number | null>(null);
  let busy = $state(false);
  // a delete asks once more before it goes
  let doomed = $state<number | null>(null);
  let conversation = $state<Entry[]>([]);
  let dialog: HTMLDialogElement;
  let applied: Filter = { ...EMPTY };

  async function load(more: boolean): Promise<void> {
    busy = true;
    try {
      const page = await loadQuestions(applied, more ? next : null);
      entries = more ? [...entries, ...page.entries] : page.entries;
      next = page.next;
    } catch (err) {
      fail(err);
    } finally {
      busy = false;
    }
  }

  function apply(event: SubmitEvent): void {
    event.preventDefault();
    const verdicts = GROUPS.filter((g) => groups.includes(g.name)).flatMap((g) => g.verdicts);
    applied = { ...draft, verdicts };
    load(false);
  }

  function reset(): void {
    groups = [];
    draft = { ...EMPTY };
    applied = { ...EMPTY };
    load(false);
  }

  async function open(session: string): Promise<void> {
    try {
      conversation = await loadConversation(session);
      dialog.showModal();
    } catch (err) {
      fail(err);
    }
  }

  async function remove(id: number): Promise<void> {
    if (doomed !== id) {
      doomed = id;
      return;
    }
    try {
      await removeQuestion(id);
      entries = entries.filter((e) => e.id !== id);
    } catch (err) {
      fail(err);
    } finally {
      doomed = null;
    }
  }

  async function setGap(e: Entry, gap: Gap): Promise<void> {
    try {
      await markGap(e.id, gap);
      e.gap = gap;
    } catch (err) {
      fail(err);
    }
  }

  onMount(() => {
    if (focus === 'gaps') draft.gap = applied.gap = 'open';
    load(false);
  });
</script>

<h2>Journal</h2>

<form class="filter" onsubmit={apply}>
  <fieldset>
    <legend class="sr-only">Verdicts</legend>
    {#each GROUPS as g (g.name)}
      <label class="check"><input type="checkbox" value={g.name} bind:group={groups} />{g.name}</label>
    {/each}
  </fieldset>
  <label>
    <span>Gap</span>
    <select bind:value={draft.gap}>
      <option value="">any</option>
      <option value="open">open</option>
      <option value="closed">closed</option>
    </select>
  </label>
  <label>
    <span>Site language</span>
    <select bind:value={draft.lang}>
      <option value="">any</option>
      <option value="en">en</option>
      <option value="uk">uk</option>
    </select>
  </label>
  <label class="grow"><span>Text</span><input type="search" bind:value={draft.text} /></label>
  <label><span>From</span><input type="date" bind:value={draft.since} /></label>
  <label><span>To</span><input type="date" bind:value={draft.until} /></label>
  <div class="buttons">
    <button type="submit" class="primary" disabled={busy}>Apply</button>
    <button type="button" onclick={reset} disabled={busy}>Reset</button>
  </div>
</form>

{#if entries.length}
  <ol class="entries">
    {#each entries as e (e.id)}
      <li>
        <p class="meta mono">
          <time datetime={e.asked_at}>{when(e.asked_at)}</time>
          <span class="badge {TONES.get(e.verdict) ?? 'off'}">{e.verdict}</span>
          {#if e.gap}<span class="badge {e.gap === 'open' ? 'miss' : 'ok'}">gap {e.gap}</span>{/if}
          <span>{e.lang}</span>
          <span>score {e.top_score?.toFixed(3) ?? '-'}</span>
          <span>{usd(e.cost_usd)}</span>
        </p>
        <p class="question prompt mono">{e.question}</p>
        <details>
          <summary>Answer</summary>
          <p class="answer">{e.answer}</p>
          <p class="meta mono">
            searched: {e.search_query ?? '-'}; tokens {e.input_tokens} in, {e.output_tokens} out
          </p>
        </details>
        <div class="actions">
          {#if e.gap}
            <a class="button" class:primary={e.gap === 'open'} href="#gap:{e.id}">
              {e.gap === 'open' ? 'Fill the gap' : 'Open the gap'}
            </a>
          {/if}
          {#if e.gap === null}
            <button type="button" onclick={() => setGap(e, 'open')}>Mark as a gap</button>
          {:else if e.gap === 'open'}
            <button type="button" onclick={() => setGap(e, null)}>Not a gap</button>
          {/if}
          <button type="button" onclick={() => open(e.session)}>Conversation</button>
          <button type="button" class:warn={doomed === e.id} onclick={() => remove(e.id)}>
            {doomed === e.id ? 'Delete for good?' : 'Delete'}
          </button>
        </div>
      </li>
    {/each}
  </ol>
  {#if next !== null}
    <button type="button" class="more" disabled={busy} onclick={() => load(true)}>Load more</button>
  {/if}
{:else if !busy}
  <p class="empty">No questions match.</p>
{/if}

<dialog bind:this={dialog} aria-labelledby="conversation-title">
  <div class="dialog-head">
    <h3 id="conversation-title">Conversation</h3>
    <button type="button" onclick={() => dialog.close()}>Close</button>
  </div>
  {#each conversation as e (e.id)}
    <div class="turn">
      <p class="meta mono">
        <time datetime={e.asked_at}>{when(e.asked_at)}</time>
        <span class="badge {TONES.get(e.verdict) ?? 'off'}">{e.verdict}</span>
      </p>
      <p class="question prompt mono">{e.question}</p>
      <p class="answer">{e.answer}</p>
    </div>
  {/each}
</dialog>

<style>
  h2 {
    margin-bottom: 16px;
    font-size: 20px;
  }

  .filter {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    gap: 10px 14px;
    margin-bottom: 18px;
    padding: 14px 16px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--panel);
    font-size: 13px;
  }

  fieldset {
    display: flex;
    flex-wrap: wrap;
    gap: 6px 14px;
    width: 100%;
    margin: 0;
    padding: 0;
    border: 0;
  }

  label {
    display: flex;
    flex-direction: column;
    gap: 4px;
    color: var(--muted);
  }

  .check {
    flex-direction: row;
    align-items: center;
    gap: 6px;
    color: var(--fg);
  }

  .grow {
    flex: 1 1 200px;
  }

  input:not([type='checkbox']),
  select {
    height: 32px;
    padding: 0 8px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--panel-2);
    color: var(--fg);
    font: inherit;
  }

  .buttons {
    display: flex;
    gap: 6px;
  }

  button,
  .button {
    padding: 5px 12px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--panel-2);
    color: var(--fg);
    font-size: 13px;
    text-decoration: none;
    cursor: pointer;
  }

  button:hover:not(:disabled),
  .button:hover {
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

  .warn {
    border-color: var(--bad);
    color: var(--bad);
  }

  .entries {
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .entries li {
    margin-bottom: 10px;
    padding: 12px 16px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--panel);
  }

  p {
    margin: 0;
  }

  .meta {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 14px;
    font-size: 12px;
    color: var(--muted);
  }

  .badge {
    padding: 0 6px;
    border: 1px solid currentColor;
    border-radius: 3px;
  }

  .ok {
    color: var(--accent);
  }

  .miss {
    color: var(--warn);
  }

  .off {
    color: var(--muted);
  }

  .bad {
    color: var(--bad);
  }

  .question {
    margin-top: 6px;
    font-weight: 700;
    overflow-wrap: anywhere;
  }

  details {
    margin-top: 6px;
    font-size: 14px;
  }

  summary {
    color: var(--muted);
    cursor: pointer;
  }

  .answer {
    margin: 6px 0;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }

  .actions {
    display: flex;
    gap: 6px;
    margin-top: 10px;
  }

  .more {
    display: block;
    margin: 6px auto 0;
  }

  .empty {
    color: var(--muted);
  }

  dialog {
    width: min(760px, 92vw);
    max-height: 84vh;
    padding: 18px 20px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--panel);
    color: var(--fg);
  }

  dialog::backdrop {
    background: rgb(0 0 0 / 0.6);
  }

  .dialog-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 12px;
  }

  h3 {
    font-size: 16px;
  }

  .turn {
    padding: 10px 0;
    border-top: 1px solid var(--line);
  }
</style>
