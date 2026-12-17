import { test, expect } from '@playwright/test';

const title = 'רשימת הדרישות והמציאות';

test.describe('Article image rendering', () => {
  test('detail renders image markup and Article schema image', async ({ page }) => {
    await page.goto('/blog/dating-second-chance-criteria');

    const article = page.locator('article', { has: page.locator('h1', { hasText: title }) });
    await expect(article).toHaveCount(1);
    await expect(article.locator('img').first()).toBeVisible();

    await expect
      .poll(async () => {
        const schemas = await page.locator('script[type="application/ld+json"]').allTextContents();
        const nodes: Record<string, unknown>[] = schemas.flatMap((content) => {
          try {
            const schema = JSON.parse(content);
            return Array.isArray(schema?.['@graph']) ? schema['@graph'] : [schema];
          } catch {
            return [];
          }
        });
        return nodes.find(
          (node) =>
            node &&
            node['@type'] === 'Article' &&
            String(node.headline || '').includes(title)
        );
      })
      .toEqual(expect.objectContaining({ image: expect.anything() }));
  });

  test('blog list renders the card image', async ({ page }) => {
    await page.goto('/blog');
    await page.getByRole('textbox', { name: 'חיפוש מאמרים' }).fill(title);
    const article = page.locator('article', { has: page.locator('h2', { hasText: title }) });
    await expect(article).toHaveCount(1);
    await expect(article.locator('img').first()).toBeVisible();
  });
});
