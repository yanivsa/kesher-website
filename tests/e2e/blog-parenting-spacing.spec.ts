import { expect, test } from '@playwright/test';
import { readFileSync } from 'node:fs';

// Playwright runs this file in Node ESM mode; read generated JSON through fs
// rather than relying on JSON import assertions unsupported by its loader.
const summaries: Array<{ id: string; category: string; date: string }> =
  JSON.parse(readFileSync('src/data/postSummaries.json', 'utf8'));

const cohort = [
  'what-is-parenting-coordination',
  'parenting-coordination-vs-mediation',
  'divorced-parents-communication',
  'parenting-time-holidays-after-divorce',
  'can-one-parent-start-parenting-coordination',
];
const cards = 'main article';
const mixedLabel = 'תצוגה מגוונת לפי נושאים. תאריכי הפרסום המקוריים נשמרים.';
const visibleSlugs = (page: import('@playwright/test').Page) =>
  page.locator('main article h2 a').evaluateAll((links) =>
    links.map((element) => element.getAttribute('href')?.split('/').pop() ?? ''),
  );

test('blog homepage paginates cleanly while staggering coordination articles and retaining true dates', async ({ page }) => {
  await page.goto('/blog');
  await expect(page.getByRole('heading', { name: 'מאמרים וקריאה מעשירה', level: 1 })).toBeVisible();
  await expect(page.getByText(mixedLabel)).toBeVisible();
  await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', 'https://kesher.saharoni.com/blog');

  const page1Slugs = await visibleSlugs(page);
  expect(page1Slugs.length).toBe(18);
  expect(new Set(page1Slugs).size).toBe(page1Slugs.length);

  // Collect all paginated slugs across pages to verify complete coverage and spacing
  const paginationNav = page.getByRole('navigation', { name: 'דפדוף בין עמודי המאמרים' });
  await expect(paginationNav).toBeVisible();
  const pageCount = await paginationNav.locator('a[href^="/blog"]').evaluateAll((links) =>
    Math.max(...links.map((el) => Number.parseInt(el.textContent?.trim() || '1', 10) || 1)),
  );
  const allSlugs: string[] = [...page1Slugs];
  for (let p = 2; p <= pageCount; p += 1) {
    await page.goto(`/blog?page=${p}`);
    await expect(page.getByRole('navigation', { name: 'דפדוף בין עמודי המאמרים' }).locator('[aria-current="page"]')).toHaveText(String(p));
    const pageSlugs = await visibleSlugs(page);
    allSlugs.push(...pageSlugs);
  }

  expect(new Set(allSlugs).size).toBe(allSlugs.length);
  expect([...allSlugs].sort()).toEqual(summaries.map((post) => post.id).sort());

  const positions = cohort.map((slug) => allSlugs.indexOf(slug));
  expect(positions.every((position) => position >= 0)).toBe(true);
  for (let index = 1; index < positions.length; index += 1) {
    expect(positions[index] - positions[index - 1]).toBeGreaterThanOrEqual(4);
  }
  const allTopicIds = summaries.filter((post) => post.category === 'תיאום הורי').map((post) => post.id);
  const allTopicPositions = allSlugs.flatMap((slug, index) => allTopicIds.includes(slug) ? [index] : []);
  expect(allTopicPositions).toHaveLength(allTopicIds.length);
  for (let index = 1; index < allTopicPositions.length; index += 1) {
    expect(allTopicPositions[index] - allTopicPositions[index - 1]).toBeGreaterThanOrEqual(4);
  }

  await page.goto('/blog');
  await page.getByRole('tab', { name: 'תיאום הורי', exact: true }).click();
  for (const slug of cohort) {
    const card = page.locator(cards).filter({ has: page.locator(`h2 a[href="/blog/${slug}"]`) });
    await expect(card.locator('time')).toHaveAttribute('datetime', '2026-11-12');
  }

  await page.getByRole('tab', { name: 'כלכלת המשפחה', exact: true }).click();
  const finance = page.locator(cards).filter({ has: page.locator('h2 a[href="/blog/financial-secrecy-couples"]') });
  await expect(finance.locator('time')).toHaveAttribute('datetime', '2026-11-17');
  await expect(finance.locator('[data-editorial-archive-slot]')).toHaveAttribute('data-editorial-archive-slot', '2026-11-07');
});

test('topic filters and search are not editorially shuffled; mobile has no overflow', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/blog');
  await expect(page.getByText(mixedLabel)).toBeVisible();

  const dims = await page.evaluate(() => ({
    scroll: document.documentElement.scrollWidth,
    viewport: document.documentElement.clientWidth,
  }));
  expect(dims.scroll).toBeLessThanOrEqual(dims.viewport);

  await page.getByRole('tab', { name: 'תיאום הורי', exact: true }).click();
  const topicSlugs = await visibleSlugs(page);
  expect(topicSlugs.length).toBeGreaterThanOrEqual(cohort.length);
  // New topic guides may be added, but the original five and their relative order remain.
  const originalOrder = topicSlugs.filter((slug) => cohort.includes(slug));
  expect(originalOrder).toEqual(cohort);
  await expect(page.getByText(mixedLabel)).toHaveCount(0);

  await page.getByRole('tab', { name: 'כלכלת המשפחה', exact: true }).click();
  expect((await visibleSlugs(page)).length).toBeGreaterThanOrEqual(17);
  expect(await page.locator('[data-editorial-archive-slot]').count()).toBeGreaterThanOrEqual(17);
  await expect(page.getByText(mixedLabel)).toHaveCount(0);

  await page.getByRole('button', { name: 'איפוס סינונים' }).click();
  await page.getByRole('textbox', { name: 'חיפוש מאמרים' }).fill('תיאום הורי');
  await expect(page.locator(cards).first()).toBeVisible();
  await expect(page.getByText(mixedLabel)).toHaveCount(0);
  const searchSlugs = await visibleSlugs(page);
  expect(searchSlugs.length).toBeGreaterThanOrEqual(2);
  expect(searchSlugs).toContain(cohort[0]);
  expect(new Set(searchSlugs).size).toBe(searchSlugs.length);
});
