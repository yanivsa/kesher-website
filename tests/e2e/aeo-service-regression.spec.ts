import { expect, test } from '@playwright/test';

const routes = [
  '/couples-counseling-ashdod',
  '/services/couples',
  '/services/parenting',
  '/services/premarital-first-year',
  '/services/couples-aliyah-relocation',
];

function schemaTypes(node: unknown): string[] {
  if (Array.isArray(node)) return node.flatMap(schemaTypes);
  if (!node || typeof node !== 'object') return [];
  return Object.entries(node).flatMap(([key, value]) =>
    key === '@type' ? (Array.isArray(value) ? value : [value]).filter((v): v is string => typeof v === 'string') : schemaTypes(value));
}

for (const route of routes) {
  test(`${route} preserves canonical and service schema without FAQPage`, async ({ page }) => {
    await page.goto(route, { waitUntil: 'domcontentloaded' });
    await expect(page.locator('h1')).toHaveCount(1);
    await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', 'https://kesher.saharoni.com' + route);
    const schemas = await page.locator('script[type="application/ld+json"]').allTextContents();
    const types = schemas.flatMap(s => schemaTypes(JSON.parse(s)));
    expect(types).not.toContain('FAQPage');
    expect(types).toContain('Service');
    expect(types).toContain('BreadcrumbList');
  });
}

for (const route of ['/services/parenting', '/services/premarital-first-year']) {
  test(`${route} exposes an immediate usable mobile WhatsApp CTA`, async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'mobile', 'Mobile CTA');
    await page.addInitScript(() => localStorage.setItem('kesher_consent_v2', 'denied'));
    await page.goto(route, { waitUntil: 'domcontentloaded' });
    const cta = page.getByRole('link', { name: 'שלחו הודעת וואטסאפ', exact: true });
    await expect(cta).toBeVisible();
    await expect(cta).toHaveAttribute('href', /^https:\/\/wa\.me\//);
    await cta.click({ trial: true });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(await page.evaluate(() => document.documentElement.clientWidth));
    await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
    await expect(cta).toBeVisible();
    await cta.click({ trial: true });
  });
}
