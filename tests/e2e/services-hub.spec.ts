import { test, expect } from '@playwright/test';
test('services hub is prerendered and links to real services', async ({page, request}) => {
  const response = await request.get('/services');
  expect(response.ok()).toBeTruthy();
  const html = await response.text();
  expect(html).toContain('https://kesher.saharoni.com/services');
  expect(html).toContain('ייעוץ זוגי, הדרכת הורים וגישור');
  await page.goto('/services');
  await expect(page.getByRole('heading', {level: 1})).toHaveCount(1);
  await expect(page.locator('main a[href="/services/couples"]')).toBeVisible();
  await expect(page.locator('main a[href="/couples-mediation-ashdod"]')).toBeVisible();
  await expect(page.locator('main a[href^="https://wa.me/"]').first()).toBeVisible();
  await expect(page.locator('main img[alt*="שירה"]')).toBeVisible();
  const paths = await page.locator('main a[href^="/services/"], main a[href^="/couples-"], main a[href^="/parenting-"], main a[href^="/financial-"], main a[href^="/family-budget"]').evaluateAll(links => [...new Set(links.map(link => link.getAttribute('href')!))]);
  for (const path of paths) {
    const result = await request.get(path);
    expect(result.ok(), path).toBeTruthy();
  }
});
test('home, local landing and general service share contact footer', async ({page}) => {
  for (const path of ['/', '/couples-mediation-ashdod', '/services/couples']) {
    await page.goto(path);
    const footer = page.locator('footer').filter({has: page.locator('a[href="/services"]')});
    await expect(footer).toHaveCount(1);
    await expect(footer.locator('a[href^="tel:"]')).toHaveCount(1);
    await expect(footer.locator('a[href^="https://wa.me/"]')).toHaveCount(1);
  }
});
