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
  };
}

// the admin API as Cloudflare Access would let it through; deleted ids are recorded
async function mockAdmin(page: Page) {
  const deleted: string[] = [];
  const entries = [entry(3, 'answered'), entry(2, 'attack'), entry(1, 'offtopic', 's0')];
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
        },
      },
    }),
  );
  await page.route('/admin/api/questions**', (route) => {
    if (route.request().method() === 'DELETE') {
      deleted.push(route.request().url().split('/').at(-1) ?? '');
      return route.fulfill({ status: 204 });
    }
    const verdicts = new URL(route.request().url()).searchParams.getAll('verdict');
    const found = verdicts.length ? entries.filter((e) => verdicts.includes(e.verdict)) : entries;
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
  await expect(page.locator('.entries li')).toHaveCount(3);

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
