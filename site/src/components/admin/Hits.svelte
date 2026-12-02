<script lang="ts">
  import type { Found } from '../../lib/admin';

  interface Props {
    found: Found;
    pick: (section: string) => void;
  }

  let { found, pick }: Props = $props();

  // the first `sent` sections above min_score are what the model would get
  function sent(i: number, score: number): boolean {
    return i < found.sent && score >= found.min_score;
  }
</script>

<table>
  <thead>
    <tr><th>#</th><th>score</th><th>section</th><th>the line that matched</th><th></th></tr>
  </thead>
  <tbody>
    {#each found.hits as h, i (h.section)}
      <tr class:sent={sent(i, h.score)}>
        <td class="mono">{i + 1}</td>
        <td class="mono">{h.score.toFixed(3)}</td>
        <td><button type="button" class="link" onclick={() => pick(h.section)}>{h.section}</button></td>
        <td class="piece">{h.piece.split('\n').at(-1)}</td>
        <td class="mono">{sent(i, h.score) ? 'to the model' : ''}</td>
      </tr>
    {/each}
  </tbody>
</table>

<style>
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

  .link {
    padding: 0;
    border: 0;
    background: none;
    color: var(--accent-2);
    font: inherit;
    text-align: left;
    text-decoration: underline;
    cursor: pointer;
  }

  .piece {
    overflow-wrap: anywhere;
  }
</style>
