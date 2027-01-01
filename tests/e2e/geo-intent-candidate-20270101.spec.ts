import { expect, test } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { readFileSync } from 'node:fs';

const summaries = JSON.parse(readFileSync(new URL('../../src/data/postSummaries.json', import.meta.url), 'utf8')) as Array<{ id: string }>;

test.beforeEach(async ({ page }) => {
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    return ['127.0.0.1', 'localhost'].includes(url.hostname) ? route.continue() : route.abort();
  });
  await page.addInitScript(() => localStorage.setItem('kesher_consent_v2', 'denied'));
});

const links: Array<[string, string[]]> = [
  ['/parenting-guidance-early-childhood', ['/blog/potty-training-regression', '/blog/potty-training-age-3-problems', '/blog/nighttime-potty-training', '/blog/boundaries-without-punishments']],
  ['/parenting-adhd-ashdod', ['/faq/parent-guidance-adhd-child', '/blog/adhd-demand-avoidance-parenting']],
  ['/services/mediation', ['/blog/family-mediation-clear-agreements', '/blog/family-mediation-safety-screening-readiness']],
  ['/services/couples', ['/faq/do-you-work-online', '/appointment']],
  ['/blog/potty-training-regression', ['/parenting-guidance-early-childhood']],
  ['/blog/nighttime-potty-training', ['/parenting-guidance-early-childhood']],
  ['/blog/potty-training-age-3-problems', ['/parenting-guidance-early-childhood']],
  ['/blog/adhd-demand-avoidance-parenting', ['/parenting-adhd-ashdod']],
  ['/faq/parent-guidance-adhd-child', ['/appointment']],
  ['/faq/do-you-work-online', ['/appointment']],
  ['/faq/how-many-couples-counseling-sessions', ['/appointment']],
  ['/faq/mediation-session-price-and-duration', ['/appointment']],
  ['/links', ['/friends', '/parenting-guidance-early-childhood', '/parenting-adhd-ashdod', '/services/mediation']],
  ['/friends', ['/links']],
];

test.describe('intent and internal links without JavaScript', () => {
  test.use({ javaScriptEnabled: false });
  for (const [path, destinations] of links) {
    test(path + ' serves contextual links', async ({ page, request }) => {
      await page.goto(path, { waitUntil: 'domcontentloaded' });
      for (const to of destinations) {
        const target = page.locator('main a[href="' + to + '"]');
        expect(await target.count(), to).toBeGreaterThan(0);
        expect((await request.get(to)).ok(), to).toBeTruthy();
      }
    });
  }
  test('archive exposes every public article in a keyboard-operable grouped list', async ({ page }) => {
    await page.goto('/blog');
    const archive = page.getByRole('region', { name: 'ארכיון המאמרים לפי תחום' });
    const anchors = await archive.locator('a').evaluateAll(items => items.map(a => a.getAttribute('href')));
    expect(new Set(anchors)).toEqual(new Set(summaries.map(post => '/blog/' + post.id)));
    expect(anchors.length).toBe(new Set(anchors).size);
    const first = archive.locator('summary').first();
    await first.focus();
    await page.keyboard.press('Enter');
    await expect(archive.locator('details').first()).toHaveAttribute('open', '');
    await expect(archive.locator('details').first().locator('a').first()).toBeVisible();
  });
});

test('dynamic archive pagination remains functional and distinct', async ({ page }) => {
  await page.goto('/blog');
  await expect(page.getByRole('region', { name: 'ארכיון המאמרים לפי תחום' })).toBeVisible();
  const firstPage = await page.locator('main article h2 a').first().getAttribute('href');
  await page.getByRole('navigation', { name: 'דפדוף בין עמודי המאמרים' }).locator('a[href="/blog?page=2"]').first().click();
  await expect(page).toHaveURL(/page=2/);
  await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', 'https://kesher.saharoni.com/blog?page=2');
  await expect(page.locator('main article h2 a').first()).not.toHaveAttribute('href', firstPage!);
  await expect(page.getByRole('region', { name: 'ארכיון המאמרים לפי תחום' })).toHaveCount(0);
});

for (const path of ['/', '/blog', '/parenting-guidance-early-childhood', '/parenting-adhd-ashdod', '/links', '/services/mediation', '/faq/parent-guidance-adhd-child']) {
  test(path + ' has no serious automated accessibility or horizontal overflow regressions', async ({ page }, testInfo) => {
    await page.setViewportSize(testInfo.project.name === 'mobile' ? { width: 390, height: 844 } : { width: 1440, height: 900 });
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await page.goto(path, { waitUntil: 'domcontentloaded' });
    const result = await new AxeBuilder({ page }).analyze();
    expect(result.violations.filter(v => ['critical', 'serious'].includes(v.impact || ''))).toEqual([]);
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(1);
    if (['/', '/parenting-guidance-early-childhood', '/services/mediation'].includes(path)) {
      await page.screenshot({ path: testInfo.outputPath('geo-page.png'), fullPage: true });
    }
  });
}
