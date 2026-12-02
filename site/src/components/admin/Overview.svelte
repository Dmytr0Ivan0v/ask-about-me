<script lang="ts">
  import { GROUPS, inGroup, loadStats, usd, type DayTotals, type Stats } from '../../lib/admin';
  import Bars from './Bars.svelte';

  interface Props {
    fail: (err: unknown) => void;
  }

  let { fail }: Props = $props();

  const PERIODS = [7, 30, 90, 365];

  let days = $state(30);
  let stats = $state<Stats | null>(null);

  // days with no questions have no totals: the charts still need a column for them
  const labels = $derived.by(() => {
    if (!stats) return [];
    const last = new Date();
    return Array.from({ length: days }, (_, i) => {
      const d = new Date(Date.UTC(last.getUTCFullYear(), last.getUTCMonth(), last.getUTCDate() - (days - 1 - i)));
      return d.toISOString().slice(0, 10);
    });
  });
  const byDay = $derived(new Map(stats?.days.map((d) => [d.day, d]) ?? []));
  // every hundredth between the lowest and the highest score, empty ones too
  const scores = $derived.by(() => {
    const found = new Map(stats?.scores.map(([score, n]) => [Math.round(score * 100), n]) ?? []);
    if (!found.size) return [];
    const low = Math.min(...found.keys());
    const high = Math.max(...found.keys());
    return Array.from({ length: high - low + 1 }, (_, i): [string, number] => [
      ((low + i) / 100).toFixed(2),
      found.get(low + i) ?? 0,
    ]);
  });
  const meters = $derived(
    stats
      ? [
          { name: 'Spent today', value: stats.now.spent_today, limit: stats.now.daily_budget, of: 'daily budget' },
          { name: 'Spent this month', value: stats.now.spent_month, limit: stats.now.monthly_limit, of: 'OpenAI limit' },
        ]
      : [],
  );

  const asked = $derived(stats?.days.reduce((sum, d) => sum + d.questions, 0) ?? 0);
  const sessions = $derived(stats?.days.reduce((sum, d) => sum + d.sessions, 0) ?? 0);
  const missed = $derived(
    stats?.days.reduce((sum, d) => sum + inGroup(d, GROUPS[1].verdicts), 0) ?? 0,
  );
  const spent = $derived(stats?.days.reduce((sum, d) => sum + d.cost_usd, 0) ?? 0);

  $effect(() => {
    const period = days;
    loadStats(period).then((s) => {
      if (period === days) stats = s;
    }, fail);
  });

  function column(pick: (day: DayTotals) => number): number[] {
    return labels.map((label) => {
      const day = byDay.get(label);
      return day ? pick(day) : 0;
    });
  }

  function share(part: number, whole: number): number {
    return whole ? Math.min(part / whole, 1) * 100 : 0;
  }
</script>

<div class="head">
  <h2>Overview</h2>
  <div class="periods" role="group" aria-label="Period">
    {#each PERIODS as p (p)}
      <button type="button" aria-pressed={p === days} onclick={() => (days = p)}>{p} days</button>
    {/each}
  </div>
</div>

{#if stats}
  <div class="tiles">
    {#each meters as m (m.name)}
      <section class="tile">
        <h3>{m.name}</h3>
        <p class="mono"><b>{usd(m.value)}</b> of {usd(m.limit)} {m.of}</p>
        <svg class="meter" viewBox="0 0 100 4" preserveAspectRatio="none" aria-hidden="true">
          <rect class="track" width="100" height="4" />
          <rect class="fill" width={share(m.value, m.limit)} height="4" />
        </svg>
      </section>
    {/each}
    <section class="tile">
      <h3>Sessions now</h3>
      <p class="mono"><b>{stats.now.open_sessions}</b> open, {stats.now.closed_sessions} closed for attacks</p>
    </section>
    <section class="tile">
      <h3>Open gaps</h3>
      <p class="mono">
        <b>{stats.now.open_gaps}</b> questions the base should answer, <a href="#journal:gaps">see them</a>
      </p>
    </section>
    <section class="tile">
      <h3>Last {days} days</h3>
      <p class="mono">
        <b>{asked}</b> questions in {sessions} sessions, {missed} not found, {usd(spent)}
      </p>
    </section>
  </div>

  <div class="charts">
    <Bars
      title="Questions per day"
      {labels}
      series={GROUPS.map((g) => ({ name: g.name, tone: g.tone, values: column((d) => inGroup(d, g.verdicts)) }))}
    />
    <Bars
      title="Spending per day, USD"
      {labels}
      series={[{ name: 'spent', tone: 'plain', values: column((d) => d.cost_usd) }]}
      format={usd}
    />
    <Bars
      title="Sessions per day"
      {labels}
      series={[{ name: 'sessions', tone: 'plain', values: column((d) => d.sessions) }]}
    />
    <Bars
      title="Best search score per question"
      labels={scores.map(([score]) => score)}
      series={[{ name: 'questions', tone: 'plain', values: scores.map(([, n]) => n) }]}
    />
  </div>
{:else}
  <p class="loading">Loading...</p>
{/if}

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

  .periods {
    display: flex;
    gap: 6px;
  }

  .periods button {
    padding: 4px 10px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--panel);
    color: var(--muted);
    font-size: 13px;
    cursor: pointer;
  }

  .periods button[aria-pressed='true'] {
    border-color: color-mix(in srgb, var(--accent) 45%, var(--line));
    color: var(--accent);
  }

  .tiles {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 12px;
    margin-bottom: 12px;
  }

  .tile {
    padding: 14px 16px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--panel);
  }

  h3 {
    font-family: var(--f-body);
    font-size: 13px;
    font-weight: 500;
    color: var(--muted);
  }

  .tile p {
    margin: 6px 0 0;
    font-size: 13px;
    color: var(--muted);
  }

  .tile b {
    font-size: 20px;
    color: var(--fg);
  }

  .meter {
    display: block;
    width: 100%;
    height: 4px;
    margin-top: 10px;
  }

  .track {
    fill: var(--line);
  }

  .fill {
    fill: var(--accent);
  }

  .charts {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(380px, 1fr));
    gap: 12px;
  }

  .loading {
    color: var(--muted);
  }
</style>
