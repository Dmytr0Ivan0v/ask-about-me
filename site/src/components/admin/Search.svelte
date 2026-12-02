<script lang="ts">
  import { search, type Found } from '../../lib/admin';
  import Hits from './Hits.svelte';

  interface Props {
    fail: (err: unknown) => void;
  }

  let { fail }: Props = $props();

  let query = $state('');
  let found = $state<Found | null>(null);
  let busy = $state(false);

  async function run(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    busy = true;
    try {
      found = await search(query);
    } catch (err) {
      fail(err);
    } finally {
      busy = false;
    }
  }

  function pick(section: string): void {
    location.hash = `knowledge:${encodeURIComponent(section)}`;
  }
</script>

<h2>Search</h2>
<p class="hint">
  What the knowledge search finds for a question, free of charge. On the site the question is rewritten in Ukrainian
  first, so write it the way a visitor's question would read in Ukrainian.
</p>

<form onsubmit={run}>
  <input type="search" bind:value={query} aria-label="Question" placeholder="Який у тебе досвід з FastAPI?" required />
  <button type="submit" class="primary" disabled={busy}>Search</button>
</form>

{#if found}
  <Hits {found} {pick} />
{/if}

<style>
  h2 {
    margin-bottom: 8px;
    font-size: 20px;
  }

  .hint {
    max-width: 72ch;
    margin: 0 0 14px;
    font-size: 14px;
    color: var(--muted);
  }

  form {
    display: flex;
    gap: 8px;
    margin-bottom: 18px;
  }

  input {
    flex: 1;
    height: 34px;
    padding: 0 10px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--panel-2);
    color: var(--fg);
    font: inherit;
  }

  button {
    padding: 5px 14px;
    border: 1px solid var(--accent);
    border-radius: var(--radius);
    background: var(--accent);
    color: var(--on-accent);
    font-size: 13px;
    cursor: pointer;
  }

  button:disabled {
    opacity: 0.6;
  }
</style>
