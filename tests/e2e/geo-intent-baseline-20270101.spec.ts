import { expect, test } from '@playwright/test';

const origin = 'https://kesher.saharoni.com';
const services = [
  '/couples-counseling-ashdod',
  '/parenting-guidance-ashdod',
  '/parenting-guidance-early-childhood',
  '/parenting-adhd-ashdod',
  '/services/couples',
  '/services/parenting',
  '/services/mediation',
];
const targets = [
  '/', ...services,
  '/faq/parent-guidance-adhd-child',
  '/faq/do-you-work-online',
  '/faq/how-many-couples-counseling-sessions',
  '/faq/mediation-session-price-and-duration',
  '/links', '/friends',
  '/blog/potty-training-regression',
  '/blog/nighttime-potty-training',
  '/blog/family-mediation-clear-agreements',
];

type SchemaNode = Record<string, unknown>;
function nodes(value: unknown): SchemaNode[] {
  if (Array.isArray(value)) return value.flatMap(nodes);
  if (!value || typeof value !== 'object') return [];
  const obj = value as SchemaNode;
  return [obj, ...Object.values(obj).flatMap(nodes)];
}
function hasType(node: SchemaNode, type: string): boolean {
  return node['@type'] === type || (Array.isArray(node['@type']) && node['@type'].includes(type));
}
function canonicalUrl(path: string): string {
  return path === '/' ? origin : origin + path;
}

// These tests preserve verified baseline guarantees, rather than claiming
// that visibility, indexing, or conversion outcomes follow from HTML alone.
test.describe('2027-01-01 GEO baseline: static HTML', () => {
  test.use({ javaScriptEnabled: false });

  for (const path of targets) {
    test(`${path} has readable HTML, canonical, metadata and valid JSON-LD`, async ({ page }) => {
      await page.route('**/*', route => {
        const url = new URL(route.request().url());
        return url.hostname === '127.0.0.1' || url.hostname === 'localhost'
          ? route.continue() : route.abort();
      });
      const response = await page.goto(path, { waitUntil: 'domcontentloaded' });
      expect(response?.status()).toBe(200);
      expect(response?.headers()['x-robots-tag'] ?? '').not.toMatch(/noindex/i);
      await expect(page.locator('html')).toHaveAttribute('lang', 'he');
      await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
      await expect(page.locator('h1')).toHaveCount(1);
      await expect(page.locator('h1')).toBeVisible();
      await expect(page.locator('title')).not.toBeEmpty();
      await expect(page.locator('meta[name="description"]')).toHaveAttribute('content', /\S/);
      const canonical = page.locator('link[rel="canonical"]');
      await expect(canonical).toHaveCount(1);
      const href = await canonical.getAttribute('href');
      expect(href?.replace(/\/$/, '')).toBe(canonicalUrl(path));
      const robots = await page.locator('meta[name="robots"]').all();
      for (const item of robots) expect(await item.getAttribute('content')).not.toMatch(/noindex/i);
      const main = page.locator('main').first();
      await expect(main).toBeVisible();
      expect((await main.innerText()).trim().length).toBeGreaterThan(100);

      const schemas = (await page.locator('script[type="application/ld+json"]').allTextContents())
        .flatMap(text => nodes(JSON.parse(text)));
      if (services.includes(path)) {
        expect(schemas.some(n => hasType(n, 'Service'))).toBe(true);
        const offers = schemas.filter(n => hasType(n, 'Offer'));
        expect(offers.some(n => String(n.price) === '500' && n.priceCurrency === 'ILS')).toBe(true);
        const text = (await main.innerText()).replace(/\s+/g, ' ');
        expect(text).toMatch(/500\s*₪|₪\s*500/);
        expect(text).toMatch(/50\s*דקות/);
        expect(await main.locator('a[href="/appointment"], a[href*="calendly.com"], a[href^="https://wa.me/"]').count()).toBeGreaterThan(0);
      }
    });
  }
});

test.describe('2027-01-01 GEO baseline: service UX', () => {
  for (const path of ['/couples-counseling-ashdod', '/parenting-guidance-ashdod', '/parenting-guidance-early-childhood', '/parenting-adhd-ashdod', '/services/couples', '/services/mediation']) {
    test(`${path} remains horizontally usable with a booking or WhatsApp link`, async ({ page }) => {
      const errors: string[] = [];
      page.on('pageerror', error => errors.push(error.message));
      await page.addInitScript(() => localStorage.setItem('kesher_consent_v2', 'denied'));
      await page.route('**/*', route => {
        const url = new URL(route.request().url());
        return url.hostname === '127.0.0.1' || url.hostname === 'localhost'
          ? route.continue() : route.abort();
      });
      await page.goto(path, { waitUntil: 'domcontentloaded' });
      await expect(page.locator('h1')).toBeVisible();
      await expect(page.locator('main').first()).toBeVisible();
      const candidates = page.locator('a[href="/appointment"], a[href*="calendly.com"], a[href^="https://wa.me/"]').filter({ visible: true });
      await expect(candidates.first()).toBeVisible();
      // Trial action only; never launch WhatsApp or create an appointment.
      await candidates.first().click({ trial: true });
      expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(1);
      expect(errors).toEqual([]);
    });
  }
});
