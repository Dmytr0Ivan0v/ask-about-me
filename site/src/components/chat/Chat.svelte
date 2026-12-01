<script lang="ts">
  import { onMount, tick } from 'svelte';
  import { ApiError, ask, loadSession, startSession, type Source } from '../../lib/api';
  import { solve } from '../../lib/turnstile';
  import type { Dict } from '../../i18n/en';
  import Entry from './Entry.svelte';

  interface Props {
    t: Dict['chat'];
    lang: string;
    sitekey: string;
    maxChars: number;
  }

  interface Turn {
    question: string;
    answer: string;
    sources: Source[];
    status: 'waiting' | 'streaming' | 'done' | 'failed';
  }

  type ErrorCode = keyof Dict['chat']['errors'];

  let { t, lang, sitekey, maxChars }: Props = $props();

  let turns = $state<Turn[]>([]);
  let left = $state<number | null>(null);
  let draft = $state('');
  let busy = $state(false);
  let checking = $state(false);
  let error = $state<ErrorCode | null>(null);
  let log: HTMLElement;
  let widget: HTMLElement;
  let field: HTMLInputElement;
  // a cookie the API recognises; checked on load, replaced by a new chat
  let session = false;

  // these errors stay until a new chat; the API would give the same answer again
  const stuck = $derived(error === 'closed' || error === 'session_limit');

  onMount(async () => {
    try {
      const restored = await loadSession();
      if (!restored) return;
      session = true;
      left = restored.questions_left;
      if (left === 0) error = 'session_limit';
      turns = restored.history.map(({ question, answer }) => ({ question, answer, sources: [], status: 'done' }));
      await tick();
      log.scrollTop = log.scrollHeight;
    } catch {
      // the chat still works: the first question starts a new session
    }
  });

  // keep the newest line in view while it streams, unless the visitor scrolled up to read
  $effect.pre(() => {
    void turns.length;
    void turns.at(-1)?.answer;
    void error;
    if (!log) return;
    const bottom = log.scrollHeight - log.scrollTop - log.clientHeight < 48;
    if (bottom) tick().then(() => log.scrollTo({ top: log.scrollHeight }));
  });

  function codeOf(err: unknown): ErrorCode {
    if (err instanceof ApiError && err.code in t.errors) return err.code as ErrorCode;
    return 'server';
  }

  async function begin(): Promise<void> {
    checking = true;
    try {
      const token = await solve(widget, sitekey, lang).catch(() => {
        throw new ApiError('turnstile');
      });
      left = (await startSession(token)).questions_left;
      session = true;
    } finally {
      checking = false;
    }
  }

  async function stream(turn: Turn): Promise<void> {
    for await (const e of ask(turn.question, lang)) {
      if (e.event === 'sources') turn.sources = e.data;
      else if (e.event === 'delta') {
        turn.status = 'streaming';
        turn.answer += e.data;
      } else if (e.event === 'replace') turn.answer = e.data;
      else if (e.event === 'done') {
        left = e.data.questions_left;
        turn.status = 'done';
      }
    }
    if (turn.status !== 'done') throw new ApiError('broken');
    if (left === 0) error = 'session_limit';
  }

  async function send(text: string): Promise<void> {
    const question = text.trim();
    if (!question || busy || stuck) return;
    busy = true;
    error = null;
    draft = '';
    turns.push({ question, answer: '', sources: [], status: 'waiting' });
    const turn = turns.at(-1)!;
    await tick();
    log.scrollTo({ top: log.scrollHeight });
    try {
      if (!session) await begin();
      try {
        await stream(turn);
      } catch (err) {
        // the session ran out while the page was open: a new one, and the same question again
        if (!(err instanceof ApiError && err.code === 'no_session')) throw err;
        session = false;
        await begin();
        await stream(turn);
      }
    } catch (err) {
      turn.status = 'failed';
      error = codeOf(err);
      // a refused question was not asked: give it back to edit
      if (!turn.answer) {
        turns.pop();
        draft = question;
      }
    } finally {
      busy = false;
    }
    if (!stuck) field.focus();
  }

  async function restart(): Promise<void> {
    if (busy) return;
    busy = true;
    try {
      await begin();
      turns = [];
      error = null;
    } catch (err) {
      error = codeOf(err);
    } finally {
      busy = false;
    }
  }
</script>

<div class="term">
  <div class="bar mono">
    <span class="lights" aria-hidden="true"><i></i><i></i><i></i></span>
    <span class="name" aria-hidden="true">~/ask-about-me</span>
    {#if left !== null}
      <span class="left" aria-live="polite">{t.left}: {left}</span>
    {/if}
    <button class="new" type="button" onclick={restart} disabled={busy}>{t.newChat}</button>
  </div>

  <!-- a scrolled region has to take focus, or a keyboard can't scroll it -->
  <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
  <div class="log mono" bind:this={log} role="log" aria-label={t.log} tabindex="0">
    {#each turns as turn, i (i)}
      <Entry {...turn} sourcesLabel={t.sources} />
    {:else}
      <p class="hint">{t.hint}</p>
      <ul class="suggestions">
        {#each t.suggestions as suggestion (suggestion)}
          <li><button type="button" onclick={() => send(suggestion)} disabled={busy}>{suggestion}</button></li>
        {/each}
      </ul>
    {/each}
    {#if checking}
      <p class="status">{t.checking}</p>
    {/if}
    <div class="widget" bind:this={widget}></div>
    {#if error}
      <p class="error" role="alert">{t.errors[error]}</p>
    {/if}
  </div>

  <form
    class="ask mono"
    onsubmit={(e) => {
      e.preventDefault();
      send(draft);
    }}
  >
    <label class="prompt" for="question"><span class="sr-only">{t.label}</span></label>
    <input
      id="question"
      bind:this={field}
      bind:value={draft}
      maxlength={maxChars}
      placeholder={t.placeholder}
      autocomplete="off"
      enterkeyhint="send"
      disabled={stuck}
    />
    <span class="count" aria-hidden="true">{draft.length}/{maxChars}</span>
    <button type="submit" disabled={busy || stuck || !draft.trim()}>{t.send}</button>
  </form>
</div>

<style>
  .term {
    display: flex;
    flex-direction: column;
    border: 1px solid var(--line);
    border-radius: 10px;
    background: var(--panel);
    box-shadow:
      0 0 0 1px var(--glow),
      0 24px 80px -24px var(--glow);
    overflow: hidden;
  }

  .bar {
    display: flex;
    align-items: center;
    gap: 14px;
    padding: 8px 10px 8px 14px;
    border-bottom: 1px solid var(--line);
    background: var(--panel-2);
    font-size: 12px;
    color: var(--muted);
  }

  .lights {
    display: inline-flex;
    gap: 6px;
  }

  .lights i {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--line);
  }

  .left {
    margin-left: auto;
  }

  .new {
    margin-left: auto;
    padding: 3px 10px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--panel);
    color: var(--fg);
    font-size: 12px;
    cursor: pointer;
  }

  .left + .new {
    margin-left: 0;
  }

  .new:hover:not(:disabled) {
    border-color: color-mix(in srgb, var(--accent) 45%, var(--line));
  }

  .log {
    height: min(56vh, 520px);
    min-height: 280px;
    padding: 16px 18px;
    overflow-y: auto;
    font-size: 14px;
  }

  .hint {
    margin: 0 0 10px;
    color: var(--muted);
  }

  .hint::before {
    content: '# ';
  }

  .suggestions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .suggestions button {
    padding: 6px 12px;
    border: 1px solid var(--line);
    border-radius: 999px;
    background: var(--panel-2);
    color: var(--fg);
    font-size: 13px;
    text-align: left;
    cursor: pointer;
    transition: border-color 0.2s;
  }

  .suggestions button:hover:not(:disabled) {
    border-color: color-mix(in srgb, var(--accent) 45%, var(--line));
  }

  .status {
    margin: 12px 0 0;
    color: var(--muted);
  }

  .error {
    margin: 12px 0 0;
    color: var(--warn);
  }

  .error::before {
    content: '! ';
  }

  .ask {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 10px 10px 10px 18px;
    border-top: 1px solid var(--line);
    background: var(--panel-2);
  }

  .ask input {
    flex: 1;
    min-width: 0;
    padding: 6px 0;
    border: 0;
    background: none;
    color: var(--fg);
    font-family: var(--f-mono);
    font-size: 14px;
  }

  .ask input::placeholder {
    color: var(--muted);
    opacity: 1;
  }

  .ask input:focus {
    outline: none;
  }

  .ask:focus-within {
    box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--accent) 45%, transparent);
  }

  .count {
    font-size: 12px;
    color: var(--muted);
  }

  .ask button {
    padding: 6px 14px;
    border: 0;
    border-radius: var(--radius);
    background: var(--accent);
    color: var(--on-accent);
    font-weight: 700;
    font-size: 13px;
    cursor: pointer;
  }

  button:disabled {
    cursor: default;
    opacity: 0.55;
  }

  @media (max-width: 560px) {
    .name {
      display: none;
    }

    /* the input stays on the first screen of a phone */
    .log {
      height: 44vh;
      min-height: 240px;
      padding: 14px;
    }

    .ask {
      padding-left: 14px;
    }
  }
</style>
