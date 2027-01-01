import { expect, test } from '@playwright/test';

test.use({ javaScriptEnabled: false });
test.beforeEach(async ({ page }) => {
  await page.route('**/*', route => {
    const u = new URL(route.request().url());
    return ['localhost','127.0.0.1'].includes(u.hostname) ? route.continue() : route.abort();
  });
});
test('online parenting and professional profile explain price, scope and next steps', async ({ page }) => {
  await page.goto('/services/parenting');
  const section = page.getByRole('region', { name: 'איך מתקיימת הדרכת הורים אונליין בזום?' });
  await expect(section).toContainText('500 ₪ כולל מע״מ');
  await expect(section).toContainText('50 דקות');
  await expect(section.locator('a[href="/faq/do-you-work-online"]')).toBeVisible();
  await expect(section.locator('a[href="/appointment"]')).toBeVisible();
  await page.goto('/about');
  await expect(page.locator('h1')).toContainText('מגשרת מוסמכת');
  await expect(page.locator('main a[href="/lectures"]').first()).toBeVisible();
  await expect(page.locator('main a[href="/appointment"]').first()).toBeVisible();
});
test('verified video metadata references visible matching public video, not shorts', async ({ page }) => {
  for (const [slug, id] of [
    ['roommates-syndrome-emotional-distance-marriage', 'oyHgglW3N3I'],
    ['adhd-demand-avoidance-parenting','9Li6q3lbaSQ'],
    ['family-mediation-clear-agreements','FuFceC3y4AI'],
  ]) {
    await page.goto('/blog/' + slug);
    const graphs = (await page.locator('script[type="application/ld+json"]').allTextContents()).flatMap(t => JSON.parse(t)['@graph'] ?? []);
    const v = graphs.find(n => n['@type'] === 'VideoObject');
    const a = graphs.find(n => n['@type'] === 'Article');
    expect(v?.embedUrl).toBe('https://www.youtube-nocookie.com/embed/' + id);
    expect(v?.uploadDate).toBeTruthy();
    expect(a?.video?.['@id']).toBe(v?.['@id']);
    await expect(page.locator('main a[href="https://www.youtube.com/watch?v=' + id + '"]').first()).toBeVisible();
  }
  await page.goto('/blog/nighttime-potty-training');
  expect((await page.locator('script[type="application/ld+json"]').allTextContents()).join(' ')).not.toContain('"@type":"VideoObject"');
});
