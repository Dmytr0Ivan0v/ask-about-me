<script lang="ts">
  // Stacked bars, one column per label. Rects only: sizes go into SVG attributes, which the CSP allows,
  // and the text stays in HTML so the stretched SVG doesn't stretch it.

  interface Series {
    name: string;
    tone: string;
    values: number[];
  }

  interface Props {
    title: string;
    labels: string[];
    series: Series[];
    format?: (value: number) => string;
  }

  let { title, labels, series, format = String }: Props = $props();

  const HEIGHT = 100;
  const totals = $derived(labels.map((_, i) => series.reduce((sum, s) => sum + (s.values[i] ?? 0), 0)));
  const top = $derived(Math.max(...totals, 0));
  const summary = $derived(series.map((s) => `${s.name} ${format(s.values.reduce((a, b) => a + b, 0))}`).join(', '));

  function stack(i: number): { tone: string; y: number; height: number }[] {
    let y = HEIGHT;
    return series.map((s) => {
      const height = top ? ((s.values[i] ?? 0) / top) * HEIGHT : 0;
      y -= height;
      return { tone: s.tone, y, height };
    });
  }

  function tip(i: number): string {
    const parts = series.filter((s) => s.values[i]).map((s) => `${s.name} ${format(s.values[i] ?? 0)}`);
    return `${labels[i]}: ${parts.join(', ') || 'none'}`;
  }
</script>

<figure>
  <figcaption>
    <span>{title}</span>
    <span class="top mono">max {format(top)}</span>
  </figcaption>
  {#if labels.length}
    <svg viewBox="0 0 {labels.length} {HEIGHT}" preserveAspectRatio="none" role="img" aria-label="{title}: {summary}">
      {#each labels as _, i (i)}
        <g>
          <title>{tip(i)}</title>
          <rect class="hit" x={i} y="0" width="1" height={HEIGHT} />
          {#each stack(i) as bar, j (j)}
            {#if bar.height}<rect class={bar.tone} x={i + 0.15} y={bar.y} width="0.7" height={bar.height} />{/if}
          {/each}
        </g>
      {/each}
    </svg>
    <div class="axis mono"><span>{labels[0]}</span><span>{labels.at(-1)}</span></div>
  {:else}
    <p class="empty">No data for this period.</p>
  {/if}
  {#if series.length > 1}
    <ul class="legend">
      {#each series as s (s.name)}<li><i class={s.tone}></i>{s.name}</li>{/each}
    </ul>
  {/if}
</figure>

<style>
  figure {
    margin: 0;
    padding: 14px 16px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--panel);
  }

  figcaption {
    display: flex;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 10px;
    font-size: 14px;
    font-weight: 600;
  }

  .top,
  .axis,
  .legend,
  .empty {
    font-size: 12px;
    font-weight: 400;
    color: var(--muted);
  }

  svg {
    display: block;
    width: 100%;
    height: 140px;
    border-bottom: 1px solid var(--line);
  }

  .hit {
    fill: transparent;
  }

  g:hover .hit {
    fill: var(--glow);
  }

  .axis {
    display: flex;
    justify-content: space-between;
    margin-top: 4px;
  }

  .empty {
    margin: 0;
    padding: 40px 0;
    text-align: center;
  }

  .legend {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 16px;
    margin: 10px 0 0;
    padding: 0;
    list-style: none;
  }

  .legend li {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }

  .legend i {
    width: 10px;
    height: 10px;
    border-radius: 2px;
  }

  .ok {
    fill: var(--accent);
    background: var(--accent);
  }

  .miss {
    fill: var(--warn);
    background: var(--warn);
  }

  .off {
    fill: var(--muted);
    background: var(--muted);
  }

  .bad {
    fill: var(--bad);
    background: var(--bad);
  }

  .plain {
    fill: var(--accent-2);
    background: var(--accent-2);
  }
</style>
