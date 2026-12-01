<script lang="ts">
  import type { Source } from '../../lib/api';
  import { parts } from '../../lib/text';

  interface Props {
    question: string;
    answer: string;
    sources: Source[];
    status: 'waiting' | 'streaming' | 'done' | 'failed';
    sourcesLabel: string;
  }

  let { question, answer, sources, status, sourcesLabel }: Props = $props();

  const live = $derived(status === 'waiting' || status === 'streaming');
</script>

<div class="entry">
  <p class="question prompt">{question}</p>
  <p class="answer" aria-busy={live}>
    {#each parts(answer) as part, i (i)}
      {#if part.href}<a href={part.href}>{part.text}</a>{:else}{part.text}{/if}
    {/each}
    {#if live}<span class="cursor" aria-hidden="true"></span>{/if}
  </p>
  {#if sources.length && status === 'done'}
    <p class="sources">
      {sourcesLabel}:
      <span lang="uk">{sources.map((s) => `${s.topic} / ${s.heading}`).join(' · ')}</span>
    </p>
  {/if}
</div>

<style>
  .entry {
    margin-bottom: 18px;
  }

  p {
    margin: 0;
  }

  .question {
    color: var(--fg);
    font-weight: 700;
    overflow-wrap: anywhere;
  }

  .answer {
    margin-top: 6px;
    color: var(--fg);
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    font-family: var(--f-body);
    font-size: 15px;
  }

  .cursor {
    display: inline-block;
    width: 0.55em;
    height: 1.05em;
    margin-left: 2px;
    vertical-align: text-bottom;
    background: var(--accent);
    animation: blink 1s steps(1) infinite;
  }

  @keyframes blink {
    50% {
      opacity: 0;
    }
  }

  .sources {
    margin-top: 6px;
    font-size: 12px;
    color: var(--muted);
  }
</style>
