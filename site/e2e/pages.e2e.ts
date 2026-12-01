import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';
import { answered, mockApi } from './mock';

// the answer is in and its cursor is gone
async function finished(page: Page) {
  await expect(page.locator('.answer').first()).toContainText('BeFund');
  await expect(page.locator('.cursor')).toHaveCount(0);
}

for (const path of ['/', '/uk/']) {
  test.describe(path, () => {
    test.beforeEach(async ({ page }) => {
      await mockApi(page, () => answered('I work at BeFund. Write to me: https://devspace.pp.ua/#contact'));
    });

    test('opens without console errors', async ({ page }) => {
      const errors: string[] = [];
      page.on('console', (m) => m.type() === 'error' && errors.push(m.text()));
      page.on('pageerror', (e) => errors.push(e.message));
      const r = await page.goto(path);
      expect(r?.status()).toBe(200);
      await expect(page.locator('h1')).toBeVisible();
      await page.waitForLoadState('networkidle');
      expect(errors).toEqual([]);
    });

    test('has no horizontal scroll on a 400 px phone', async ({ page }) => {
      await page.setViewportSize({ width: 400, height: 850 });
      await page.goto(path);
      await page.locator('.suggestions button').first().click();
      await finished(page);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      expect(overflow).toBeLessThanOrEqual(0);
    });

    for (const theme of ['dark', 'light']) {
      test(`has no serious accessibility violations in the ${theme} theme`, async ({ page }) => {
        await page.addInitScript((t) => localStorage.setItem('theme', t), theme);
        await page.goto(path);
        await page.waitForLoadState('networkidle');
        // the empty chat and one with an answer
        for (const step of ['empty', 'answered']) {
          if (step === 'answered') {
            await page.locator('.suggestions button').first().click();
            await finished(page);
          }
          const { violations } = await new AxeBuilder({ page }).analyze();
          const serious = violations
            .filter((v) => v.impact === 'serious' || v.impact === 'critical')
            .map((v) => `${step} ${v.id}: ${v.nodes.map((n) => n.target.join(' ')).slice(0, 3).join(', ')}`);
          expect(serious).toEqual([]);
        }
      });
    }
  });
}

test('an unknown address gets the 404 page', async ({ page }) => {
  const r = await page.goto('/no-such-page/');
  expect(r?.status()).toBe(404);
  await expect(page.getByRole('heading', { name: '404' })).toBeVisible();
});

test('the language switch keeps the page', async ({ page }) => {
  await mockApi(page, () => answered('Hi.'));
  await page.goto('/');
  await page.getByRole('link', { name: 'Українська' }).click();
  await expect(page).toHaveURL(/\/uk\/$/);
  await expect(page.locator('html')).toHaveAttribute('lang', 'uk');
});

test('the theme switch turns the light theme on and keeps it', async ({ page }) => {
  await mockApi(page, () => answered('Hi.'));
  await page.goto('/');
  const button = page.getByRole('button', { name: 'Light theme' });
  await button.click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await expect(button).toHaveAttribute('aria-pressed', 'true');
});

test('the note under the chat leads to the contacts, and a contact opens on a click', async ({ page }) => {
  await mockApi(page, () => answered('Hi.'));
  await page.goto('/');
  await page.getByRole('link', { name: 'write to me' }).click();
  await expect(page).toHaveURL(/#contact$/);
  const contacts = page.locator('#contact');
  await contacts.getByRole('button', { name: 'Show' }).first().click();
  await expect(contacts.locator('a[href^="mailto:"]')).toBeFocused();
  await expect(contacts.getByRole('button', { name: 'Show' })).toHaveCount(2);
});
