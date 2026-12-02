<script lang="ts">
  import { onMount } from 'svelte';
  import {
    addTopic,
    loadKnowledge,
    loadVersions,
    Refused,
    removeSection,
    retitle,
    saveSection,
    when,
    type Draft,
    type Topic,
    type Version,
  } from '../../lib/admin';
  import Gap from './Gap.svelte';

  interface Props {
    fail: (err: unknown) => void;
    focus: string | null; // a section key from the search tab
    gap: number | null; // a question from the journal to fill the base for
  }

  let { fail, focus, gap }: Props = $props();

  let topics = $state<Topic[]>([]);
  let draft = $state<Draft | null>(null);
  let base = $state<Draft | null>(null);
  let history = $state<Version[]>([]);
  let deleted = $state<Version[]>([]);
  let notice = $state<string | null>(null);
  let busy = $state(false);
  let doomed = $state(false);
  let topicForm = $state<{ key: string; title: string } | null>(null);
  let titling = $state<{ key: string; title: string } | null>(null);
  let saved = $state(0);

  const dirty = $derived(
    draft !== null &&
      (base === null || draft.topic !== base.topic || draft.heading !== base.heading || draft.text !== base.text),
  );

  async function refresh(): Promise<void> {
    [topics, deleted] = await Promise.all([loadKnowledge(), loadVersions(null, true)]);
  }

  // every write: the error goes to the page, a refused field to the notice next to the form
  async function act(work: () => Promise<void>, refused: Record<number, string> = {}): Promise<void> {
    busy = true;
    notice = null;
    try {
      await work();
    } catch (err) {
      if (err instanceof Refused && refused[err.status]) notice = refused[err.status] ?? null;
      else fail(err);
    } finally {
      busy = false;
    }
  }

  async function open(id: number): Promise<void> {
    if (dirty) {
      notice = 'Save or discard the changes first.';
      return;
    }
    for (const t of topics) {
      const s = t.sections.find((s) => s.id === id);
      if (!s) continue;
      draft = { id, topic: t.key, heading: s.heading, text: s.text };
      base = { ...draft };
      doomed = false;
      notice = null;
      history = await loadVersions(id);
    }
  }

  async function openKey(key: string | null): Promise<void> {
    for (const t of topics) {
      const s = t.sections.find((s) => `${t.key}#${s.heading}` === key);
      if (s) await open(s.id);
    }
  }

  function blank(topic: string, heading = '', text = ''): void {
    if (dirty) {
      notice = 'Save or discard the changes first.';
      return;
    }
    draft = { id: null, topic, heading, text };
    base = null;
    history = [];
    doomed = false;
  }

  function discard(): void {
    draft = base ? { ...base } : null;
    notice = null;
  }

  const SECTION_REFUSED = {
    409: 'This topic has a section with this heading already.',
    422: 'One-line heading, and no lines starting with # in the text.',
  };

  function save(): Promise<void> {
    return act(async () => {
      if (!draft) return;
      const id = await saveSection(draft);
      base = null;
      await refresh();
      draft = null;
      await open(id);
      saved += 1;
      notice = 'Saved. The search uses it now.';
    }, SECTION_REFUSED);
  }

  function remove(): Promise<void> {
    if (!doomed) {
      doomed = true;
      return Promise.resolve();
    }
    return act(async () => {
      if (draft?.id == null) return;
      await removeSection(draft.id);
      draft = base = null;
      history = [];
      await refresh();
      saved += 1;
      notice = 'Deleted. It is in the list of deleted sections if you need it back.';
    });
  }

  function createTopic(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    return act(
      async () => {
        if (!topicForm) return;
        await addTopic(topicForm.key, topicForm.title);
        topicForm = null;
        await refresh();
      },
      { 409: 'This key is taken.', 422: 'Key: lowercase latin letters, digits and dashes.' },
    );
  }

  function saveTitle(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    return act(
      async () => {
        if (!titling) return;
        await retitle(titling.key, titling.title);
        titling = null;
        await refresh();
      },
      { 422: 'A title is one line.' },
    );
  }

  function load(v: Version): void {
    if (draft) draft = { ...draft, topic: v.topic, heading: v.heading, text: v.text };
  }

  onMount(async () => {
    try {
      await refresh();
      await openKey(focus);
    } catch (err) {
      fail(err);
    }
  });
</script>

<div class="head">
  <h2>Knowledge</h2>
  <div class="tools">
    <button type="button" onclick={() => (topicForm = { key: '', title: '' })}>New topic</button>
    <a class="button" href="/admin/api/knowledge/export" download>Export .md</a>
  </div>
</div>

{#if gap !== null}
  <Gap id={gap} {saved} {fail} pick={openKey} />
{/if}

{#if topicForm}
  <form class="inline" onsubmit={createTopic}>
    <label><span>Key, the file name</span><input bind:value={topicForm.key} required placeholder="hobbies" /></label>
    <label class="grow"><span>Title, in Ukrainian</span><input bind:value={topicForm.title} required /></label>
    <button type="submit" class="primary" disabled={busy}>Add topic</button>
    <button type="button" onclick={() => (topicForm = null)}>Cancel</button>
  </form>
{/if}

<div class="layout">
  <nav aria-label="Sections">
    {#each topics as t (t.key)}
      <section class="topic">
        {#if titling?.key === t.key}
          <form class="title-form" onsubmit={saveTitle}>
            <input bind:value={titling.title} aria-label="Topic title" required />
            <button type="submit" disabled={busy}>Save</button>
          </form>
        {:else}
          <h3>
            <span>{t.title}</span>
            <button type="button" class="link" onclick={() => (titling = { key: t.key, title: t.title })}>rename</button>
          </h3>
        {/if}
        <p class="key mono">{t.key}.md</p>
        <ul>
          {#each t.sections as s (s.id)}
            <li>
              <button type="button" aria-current={draft?.id === s.id ? 'true' : undefined} onclick={() => open(s.id)}>
                {s.heading} <small class="mono" title="searched by {s.pieces} lines">{s.pieces}</small>
              </button>
            </li>
          {/each}
        </ul>
        <button type="button" class="link" onclick={() => blank(t.key)}>+ section</button>
      </section>
    {/each}
    {#if deleted.length}
      <details class="deleted">
        <summary>Deleted sections ({deleted.length})</summary>
        <ul>
          {#each deleted as v (v.id)}
            <li>
              <span>{v.topic} / {v.heading}</span>
              <button type="button" class="link" onclick={() => blank(v.topic, v.heading, v.text)}>restore</button>
            </li>
          {/each}
        </ul>
      </details>
    {/if}
  </nav>

  <div class="editor">
    {#if notice}<p class="notice" role="status">{notice}</p>{/if}
    {#if draft}
      <form
        onsubmit={(e) => {
          e.preventDefault();
          save();
        }}
      >
        <div class="row">
          <label>
            <span>Topic</span>
            <select bind:value={draft.topic}>
              {#each topics as t (t.key)}<option value={t.key}>{t.title}</option>{/each}
            </select>
          </label>
          <label class="grow"><span>Heading</span><input bind:value={draft.heading} required /></label>
        </div>
        <label>
          <span>Text: in Ukrainian, first person; every line or list item is searched on its own</span>
          <textarea class="mono" bind:value={draft.text} rows="16" required></textarea>
        </label>
        <div class="row">
          <button type="submit" class="primary" disabled={busy || !dirty}>
            {draft.id === null ? 'Add section' : 'Save'}
          </button>
          <button type="button" onclick={discard} disabled={busy || !dirty}>Discard changes</button>
          {#if draft.id !== null}
            <button type="button" class="danger" class:armed={doomed} onclick={remove} disabled={busy}>
              {doomed ? 'Delete for good?' : 'Delete'}
            </button>
          {/if}
          {#if dirty}<span class="unsaved">unsaved</span>{/if}
        </div>
      </form>
      {#if history.length > 1}
        <details class="history">
          <summary>Earlier versions ({history.length - 1})</summary>
          <ul>
            {#each history.slice(1) as v (v.id)}
              <li>
                <time datetime={v.saved_at} class="mono">{when(v.saved_at)}</time>
                <span>{v.heading}</span>
                <button type="button" class="link" onclick={() => load(v)}>load into the editor</button>
              </li>
            {/each}
          </ul>
        </details>
      {/if}
    {:else}
      <p class="empty">Pick a section on the left, or add one.</p>
    {/if}
  </div>
</div>

<style>
  .head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 16px;
  }

  h2 {
    font-size: 20px;
  }

  .tools,
  .row {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    gap: 8px 10px;
  }

  .layout {
    display: grid;
    grid-template-columns: minmax(240px, 320px) 1fr;
    align-items: start;
    gap: 16px;
  }

  nav,
  .editor,
  .inline {
    padding: 14px 16px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--panel);
  }

  .inline {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    gap: 10px;
    margin-bottom: 16px;
  }

  .topic + .topic {
    margin-top: 14px;
    padding-top: 12px;
    border-top: 1px solid var(--line);
  }

  h3 {
    display: flex;
    justify-content: space-between;
    gap: 8px;
    font-family: var(--f-body);
    font-size: 14px;
  }

  .key {
    margin: 0 0 6px;
    font-size: 11px;
    color: var(--muted);
  }

  ul {
    margin: 0;
    padding: 0;
    list-style: none;
  }

  nav li button {
    display: flex;
    justify-content: space-between;
    gap: 8px;
    width: 100%;
    padding: 3px 6px;
    border: 0;
    border-radius: 4px;
    background: none;
    color: var(--fg);
    font-size: 13px;
    text-align: left;
    cursor: pointer;
  }

  nav li button:hover,
  nav li button[aria-current] {
    background: var(--glow);
  }

  nav li button[aria-current] {
    color: var(--accent);
  }

  small {
    color: var(--muted);
  }

  .deleted {
    margin-top: 16px;
    font-size: 13px;
  }

  .deleted li,
  .history li {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 10px;
    padding: 3px 0;
  }

  .title-form {
    display: flex;
    gap: 6px;
  }

  label {
    display: flex;
    flex-direction: column;
    gap: 4px;
    margin-bottom: 10px;
    font-size: 13px;
    color: var(--muted);
  }

  .grow {
    flex: 1 1 220px;
  }

  input,
  select,
  textarea {
    padding: 6px 8px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--panel-2);
    color: var(--fg);
    font: inherit;
  }

  textarea {
    resize: vertical;
    font-size: 13px;
    line-height: 1.5;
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

  .danger.armed {
    border-color: var(--bad);
    color: var(--bad);
  }

  .link {
    padding: 0;
    border: 0;
    background: none;
    color: var(--accent-2);
    font-size: 12px;
  }

  .unsaved {
    align-self: center;
    font-size: 12px;
    color: var(--warn);
  }

  .notice {
    margin: 0 0 12px;
    font-size: 13px;
    color: var(--warn);
  }

  .history {
    margin-top: 16px;
    font-size: 13px;
  }

  summary {
    color: var(--muted);
    cursor: pointer;
  }

  .empty {
    margin: 0;
    color: var(--muted);
  }

  @media (max-width: 760px) {
    .layout {
      grid-template-columns: 1fr;
    }
  }
</style>
