<script lang="ts">
  import { parts } from '../../lib/text';

  interface Props {
    question: string;
    answer: string;
    status: 'waiting' | 'streaming' | 'done' | 'failed';
  }

  let { question, answer, status }: Props = $props();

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
</style>
