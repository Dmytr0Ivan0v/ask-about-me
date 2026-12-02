<script lang="ts">
  import { search, type Found } from '../../lib/admin';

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

  // the first `sent` sections above min_score are what the model would get
  function sent(i: number, score: number): boolean {
    return found !== null && i < found.sent && score >= found.min_score;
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
  <table>
    <thead>
      <tr><th>#</th><th>score</th><th>section</th><th>the line that matched</th><th></th></tr>
    </thead>
    <tbody>
      {#each found.hits as h, i (h.section)}
        <tr class:sent={sent(i, h.score)}>
          <td class="mono">{i + 1}</td>
          <td class="mono">{h.score.toFixed(3)}</td>
          <td><a href="#knowledge:{encodeURIComponent(h.section)}">{h.section}</a></td>
          <td class="piece">{h.piece.split('\n').at(-1)}</td>
          <td class="mono">{sent(i, h.score) ? 'to the model' : ''}</td>
        </tr>
      {/each}
    </tbody>
  </table>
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

  table {
    width: 100%;
    border-collapse: collapse;
    border: 1px solid var(--line);
    background: var(--panel);
    font-size: 13px;
  }

  th,
  td {
    padding: 7px 10px;
    border-bottom: 1px solid var(--line);
    text-align: left;
    vertical-align: top;
  }

  th {
    font-weight: 500;
    color: var(--muted);
  }

  tr.sent td:first-child {
    box-shadow: inset 3px 0 0 var(--accent);
  }

  tr.sent td:last-child {
    color: var(--accent);
  }

  .piece {
    overflow-wrap: anywhere;
  }
</style>
