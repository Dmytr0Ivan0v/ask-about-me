import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';

const today = new Date().toISOString().slice(0, 10);

function entry(id: number, verdict: string, session = 's1') {
  return {
    id,
    asked_at: `${today}T10:0${id}:00Z`,
    session,
    lang: 'en',
    question: `Question ${id}`,
    search_query: `Питання ${id}`,
    answer: `Answer ${id}`,
    top_score: verdict === 'answered' ? 0.812 : null,
    verdict,
    input_tokens: 1500,
    output_tokens: 120,
    cost_usd: 0.00012,
    gap: verdict === 'not_found' ? 'open' : null,
  };
}

// the admin API as Cloudflare Access would let it through; deleted ids are recorded
async function mockAdmin(page: Page) {
  const deleted: string[] = [];
  const entries = [entry(4, 'not_found'), entry(3, 'answered'), entry(2, 'attack'), entry(1, 'offtopic', 's0')];
  await page.route('/admin/api/stats*', (route) =>
    route.fulfill({
      json: {
        days: [
          {
            day: today,
            questions: 3,
            sessions: 2,
            verdicts: { answered: 1, attack: 1, offtopic: 1 },
            cost_usd: 0.00036,
          },
        ],
        scores: [
          [0.78, 1],
          [0.81, 2],
        ],
        now: {
          spent_today: 0.00036,
          daily_budget: 0.15,
          spent_month: 0.01,
          monthly_limit: 5,
          open_sessions: 1,
          closed_sessions: 0,
          open_gaps: 1,
        },
      },
    }),
  );
  await page.route('/admin/api/questions**', (route) => {
    if (route.request().method() === 'DELETE') {
      deleted.push(route.request().url().split('/').at(-1) ?? '');
      return route.fulfill({ status: 204 });
    }
    const query = new URL(route.request().url()).searchParams;
    const verdicts = query.getAll('verdict');
    const found = entries.filter(
      (e) => (!verdicts.length || verdicts.includes(e.verdict)) && (!query.get('gap') || e.gap === query.get('gap')),
    );
    return route.fulfill({ json: { entries: found, next: null } });
  });
  await page.route('/admin/api/sessions/s1', (route) =>
    route.fulfill({ json: [entry(2, 'attack'), entry(3, 'answered')] }),
  );
  return deleted;
}

test('the overview opens without console errors and passes axe', async ({ page }) => {
  await mockAdmin(page);
  const errors: string[] = [];
  page.on('console', (m) => m.type() === 'error' && errors.push(m.text()));
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto('/admin/');
  await expect(page.getByRole('heading', { name: 'Overview' })).toBeVisible();
  await expect(
    page.getByRole('img', { name: /Questions per day: answered 1, not found 0, off-topic 1, attacks 1/ }),
  ).toBeVisible();
  await expect(page.getByText('$0.0004 of $0.1500 daily budget')).toBeVisible();
  expect(errors).toEqual([]);
  const { violations } = await new AxeBuilder({ page }).analyze();
  expect(violations.filter((v) => v.impact === 'serious' || v.impact === 'critical').map((v) => v.id)).toEqual([]);
});

test('the journal filters, shows a conversation and deletes after a second click', async ({ page }) => {
  const deleted = await mockAdmin(page);
  await page.goto('/admin/#journal');
  await expect(page.locator('.entries li')).toHaveCount(4);

  await page.getByLabel('attacks').check();
  await page.getByRole('button', { name: 'Apply' }).click();
  await expect(page.locator('.entries li')).toHaveCount(1);

  await page.getByRole('button', { name: 'Conversation' }).click();
  const dialog = page.getByRole('dialog', { name: 'Conversation' });
  await expect(dialog.locator('.turn')).toHaveCount(2);
  await dialog.getByRole('button', { name: 'Close' }).click();

  await page.getByRole('button', { name: 'Delete' }).click();
  expect(deleted).toEqual([]);
  await page.getByRole('button', { name: 'Delete for good?' }).click();
  await expect(page.locator('.entries li')).toHaveCount(0);
  expect(deleted).toEqual(['2']);
});

test('an ended Access session asks for a reload', async ({ page }) => {
  await page.route('/admin/api/**', (route) =>
    route.fulfill({ status: 302, headers: { Location: 'https://team.cloudflareaccess.com/' } }),
  );
  await page.goto('/admin/');
  await expect(page.getByRole('alert')).toContainText('Reload the page to sign in again');
});

// the knowledge API with one topic; saved bodies are recorded, a heading 'Taken' gets a 409
async function mockKnowledge(page: Page) {
  const saved: { method: string; body: unknown }[] = [];
  const section = { id: 7, heading: 'Мій стек', text: '- Мова: Python.', pieces: 1, updated_at: `${today}T10:00:00Z` };
  await page.route('/admin/api/knowledge', (route) =>
    route.fulfill({ json: [{ key: 'skills', title: 'Технічні навички', sections: [section] }] }),
  );
  await page.route('/admin/api/knowledge/versions**', (route) => route.fulfill({ json: [] }));
  await page.route('/admin/api/knowledge/sections**', (route) => {
    const body = route.request().postDataJSON() as { heading: string };
    saved.push({ method: route.request().method(), body });
    if (body.heading === 'Taken') return route.fulfill({ status: 409, json: { detail: 'taken' } });
    return route.fulfill({ json: { id: 7 } });
  });
  await page.route('/admin/api/search', (route) =>
    route.fulfill({
      json: {
        hits: [
          { section: 'skills#Мій стек', piece: 'Технічні навички. Мій стек\nМова: Python.', score: 0.86 },
          { section: 'profile#Хто я', piece: 'Профіль. Хто я\nЯ розробник.', score: 0.74 },
        ],
        sent: 3,
        min_score: 0.75,
      },
    }),
  );
  return saved;
}

test('a section is edited and saved, and a taken heading is explained', async ({ page }) => {
  const saved = await mockKnowledge(page);
  await page.goto('/admin/#knowledge');
  await page.getByRole('button', { name: /Мій стек/ }).click();
  const text = page.getByLabel(/Text: in Ukrainian/);
  await expect(text).toHaveValue('- Мова: Python.');
  await expect(page.getByRole('button', { name: 'Save' })).toBeDisabled();

  await text.fill('- Мова: Python, TypeScript.');
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('status')).toContainText('Saved');
  expect(saved[0]).toEqual({
    method: 'PUT',
    body: { topic: 'skills', heading: 'Мій стек', text: '- Мова: Python, TypeScript.' },
  });

  await page.getByLabel('Heading').fill('Taken');
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('status')).toContainText('has a section with this heading');

  const { violations } = await new AxeBuilder({ page }).analyze();
  expect(violations.filter((v) => v.impact === 'serious' || v.impact === 'critical').map((v) => v.id)).toEqual([]);
});

test('the search marks what goes to the model and leads to the section', async ({ page }) => {
  await mockKnowledge(page);
  await page.goto('/admin/#search');
  await page.getByLabel('Question').fill('Яка мова?');
  await page.getByRole('button', { name: 'Search' }).click();
  const rows = page.locator('tbody tr');
  await expect(rows).toHaveCount(2);
  // the second one is below min_score: the model would not get it
  await expect(rows.nth(0)).toContainText('to the model');
  await expect(rows.nth(1)).not.toContainText('to the model');

  await page.getByRole('button', { name: 'skills#Мій стек' }).click();
  await expect(page.getByLabel(/Text: in Ukrainian/)).toHaveValue('- Мова: Python.');
});

test('a gap is filled from the journal: the search runs again after a save, then the question is asked again', async ({
  page,
}) => {
  await mockAdmin(page);
  await mockKnowledge(page);
  const marked: unknown[] = [];
  await page.route('/admin/api/questions/4**', (route) => {
    const url = route.request().url();
    if (url.endsWith('/gap')) {
      marked.push(route.request().postDataJSON());
      return route.fulfill({ status: 204 });
    }
    if (url.endsWith('/retry')) {
      const json = { verdict: 'answered', answer: 'I know Python.', search_query: 'Питання 4', top_score: 0.86 };
      return route.fulfill({ json: { ...json, cost_usd: 0.0003 } });
    }
    return route.fulfill({ json: entry(4, 'not_found') });
  });
  let searches = 0;
  page.on('request', (r) => {
    if (r.url().endsWith('/admin/api/search')) searches += 1;
  });

  await page.goto('/admin/#journal:gaps');
  await expect(page.locator('.entries li')).toHaveCount(1);
  await page.getByRole('link', { name: 'Fill the gap' }).click();

  const gap = page.locator('.gap');
  await expect(gap).toContainText('Question 4');
  await expect(gap.locator('tbody tr')).toHaveCount(2);
  await gap.getByRole('button', { name: 'skills#Мій стек' }).click();
  await page.getByLabel(/Text: in Ukrainian/).fill('- Мова: Python, Rust.');
  await page.getByRole('button', { name: 'Save', exact: true }).click();
  await expect.poll(() => searches).toBe(2);

  await gap.getByRole('button', { name: 'Ask again' }).click();
  await expect(gap.getByRole('status')).toContainText('I know Python.');
  await gap.getByRole('button', { name: 'Close the gap' }).click();
  await expect(gap).toContainText('gap closed');
  expect(marked).toEqual([{ gap: 'closed' }]);

  const { violations } = await new AxeBuilder({ page }).analyze();
  expect(violations.filter((v) => v.impact === 'serious' || v.impact === 'critical').map((v) => v.id)).toEqual([]);
});
