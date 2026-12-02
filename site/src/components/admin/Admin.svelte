<script lang="ts">
  import { onMount } from 'svelte';
  import { SignedOut } from '../../lib/admin';
  import Journal from './Journal.svelte';
  import Overview from './Overview.svelte';

  type Tab = 'overview' | 'journal';

  let tab = $state<Tab>('overview');
  let problem = $state<string | null>(null);

  function fail(err: unknown): void {
    problem =
      err instanceof SignedOut
        ? 'The Cloudflare Access session has ended. Reload the page to sign in again.'
        : `Request failed: ${err instanceof Error ? err.message : String(err)}`;
  }

  // the tab lives in the address, so a reload keeps it
  function sync(): void {
    tab = location.hash === '#journal' ? 'journal' : 'overview';
  }

  onMount(() => {
    sync();
    addEventListener('hashchange', sync);
    return () => removeEventListener('hashchange', sync);
  });
</script>

<header>
  <div class="wrap">
    <p class="brand mono"><a href="/">ask-about-me</a><span>/admin</span></p>
    <nav>
      <a href="#overview" aria-current={tab === 'overview' ? 'page' : undefined}>Overview</a>
      <a href="#journal" aria-current={tab === 'journal' ? 'page' : undefined}>Journal</a>
    </nav>
  </div>
</header>

<main class="wrap">
  {#if problem}
    <p class="problem" role="alert">{problem}</p>
  {/if}
  {#if tab === 'overview'}
    <Overview {fail} />
  {:else}
    <Journal {fail} />
  {/if}
</main>

<style>
  :global(:root) {
    --bad: #ff7b72;
    --wrap: 1200px;
  }

  :global(:root[data-theme='light']) {
    --bad: #b42318;
  }

  header {
    border-bottom: 1px solid var(--line);
    background: var(--panel);
  }

  header .wrap {
    display: flex;
    align-items: center;
    gap: 24px;
    padding-block: 12px;
  }

  .brand {
    margin: 0;
    font-weight: 700;
  }

  .brand a {
    color: var(--fg);
    text-decoration: none;
  }

  .brand span {
    color: var(--muted);
  }

  nav {
    display: flex;
    gap: 18px;
  }

  nav a {
    color: var(--muted);
    font-size: 14px;
    text-decoration: none;
  }

  nav a[aria-current] {
    color: var(--accent);
  }

  main {
    padding-block: 24px 48px;
  }

  .problem {
    margin: 0 0 16px;
    padding: 10px 14px;
    border: 1px solid var(--bad);
    border-radius: var(--radius);
    color: var(--bad);
  }
</style>
