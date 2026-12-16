import { readFileSync } from 'node:fs';
import { expect, test } from '@playwright/test';

const posts = JSON.parse(
  readFileSync(new URL('../../src/data/posts.json', import.meta.url), 'utf8')
) as Array<{ category?: string }>;
const expectedMediationCount = Math.min(
  18,
  posts.filter((post) => post.category === 'גישור' || post.category === 'גישור משפחתי').length
);

test.describe('Site review P0/P1/P2 fixes', () => {
  test('mobile homepage has no oversized empty gap before Shira image', async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto('/');

    const metrics = await page.evaluate(() => {
      const trust = document.querySelector('[aria-label="פרטי השירות"]');
      const img = document.querySelector('main img[src="/images/shira-saharoni.webp"]');
      if (!trust || !img) return null;
      const trustRect = trust.getBoundingClientRect();
      const imgRect = img.getBoundingClientRect();
      return {
        trustHeight: trustRect.height,
        gapBetweenTrustAndImg: imgRect.top - trustRect.bottom,
      };
    });

    expect(metrics).not.toBeNull();
    expect(metrics!.trustHeight).toBeLessThan(120);
    expect(metrics!.gapBetweenTrustAndImg).toBeLessThan(140);
  });

  test('cookie banner does not obscure primary CTA button on /services/couples mobile first visit', async ({ browser }) => {
    const context = await browser.newContext({ viewport: { width: 390, height: 844 } });
    try {
      const page = await context.newPage();
      await page.goto('/services/couples');
      const cta = page.locator('main header a[href="/appointment"]').first();
      await expect(cta).toBeVisible();
      const box = await cta.boundingBox();
      expect(box).not.toBeNull();

      const hitTag = await page.evaluate(({ x, y }) => {
        const el = document.elementFromPoint(x, y);
        return el?.closest('a')?.getAttribute('href') ?? null;
      }, { x: box!.x + box!.width / 2, y: box!.y + box!.height / 2 });

      expect(hitTag).toBe('/appointment');
    } finally {
      await context.close();
    }
  });

  test('contact form supports mediation and neutral default instead of forcing couples', async ({ page }) => {
    await page.goto('/contact?service=mediation');
    await expect(page.locator('#service')).toHaveValue('mediation');

    await page.goto('/contact');
    await expect(page.locator('#service')).toHaveValue('general');
  });

  test('mediation FAQ detail routes are prerendered with 200 and indexable without JavaScript', async ({ browser }) => {
    const context = await browser.newContext({ javaScriptEnabled: false, baseURL: 'http://127.0.0.1:4173' });
    try {
      const page = await context.newPage();
      for (const slug of [
        'mediation-neighbors-work-business-partners',
        'mediation-legal-agreement-drafting',
        'mediation-session-price-and-duration',
      ]) {
        const response = await page.goto(`/faq/${slug}`);
        expect(response?.status()).toBe(200);
        await expect(page.locator('h1')).toBeVisible();
        const robotsCount = await page.locator('meta[name="robots"]').count();
        if (robotsCount > 0) {
          const robots = await page.locator('meta[name="robots"]').first().getAttribute('content');
          expect(robots ?? '').not.toContain('noindex');
        }
      }
    } finally {
      await context.close();
    }
  });

  test('blog subcategories stay visible after selection and mediation categories are unified', async ({ page }) => {
    await page.goto('/blog');
    await page.getByRole('tab', { name: 'הדרכת הורים', exact: true }).click();
    const subRow = page.getByRole('tablist', { name: 'תתי־נושאים בהדרכת הורים' });
    await expect(subRow).toBeVisible();
    const secondSub = subRow.getByRole('tab').nth(1);
    await secondSub.click();
    await expect(subRow).toBeVisible();
    await expect(secondSub).toHaveAttribute('aria-selected', 'true');

    await expect(page.getByRole('tab', { name: 'גישור משפחתי', exact: true })).toHaveCount(0);
    await page.getByRole('tab', { name: 'גישור', exact: true }).click();
    expect(expectedMediationCount).toBeGreaterThanOrEqual(2);
    await expect(page.locator('main article')).toHaveCount(expectedMediationCount);
  });

  test('pacifier-weaning omits conflict lead magnet and links to relevant tool and age-four guide', async ({ page }) => {
    await page.goto('/blog/pacifier-weaning');
    await expect(page.getByText('5 משפטים שעוזרים לעצור הסלמה בזמן ריב')).toHaveCount(0);
    await expect(page.locator('a[href="/tools/emotional-regulation"]')).toBeVisible();
    await expect(page.locator('a[href="/blog/pacifier-weaning-age-four"]').first()).toBeVisible();
  });
});
