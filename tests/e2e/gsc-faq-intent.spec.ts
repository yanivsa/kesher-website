import { test, expect } from '@playwright/test';

const cases = [
  ['can-trust-be-rebuilt-after-infidelity', 'איך בונים אמון אחרי בגידה?', '/services/couples'],
  ['parent-guidance-adhd-child', 'הדרכת הורים לילדים עם הפרעת קשב וריכוז', '/tools/emotional-regulation'],
  ['what-age-parent-guidance', 'הדרכת הורים מגיל שנתיים', '/parenting-guidance-early-childhood'],
] as const;

for (const [slug, title, related] of cases) {
  test(`FAQ query-intent and contextual link: ${slug}`, async ({ page, request }) => {
    const path = '/faq/' + slug;
    const response = await request.get(path);
    expect(response.ok()).toBeTruthy();
    expect(await response.text()).toContain(title);
    await page.goto(path);
    await expect(page).toHaveTitle(new RegExp(title.replace(/[?]/g, '\\?')));
    await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', 'https://kesher.saharoni.com' + path);
    await expect(page.locator('main a[href="' + related + '"]').first()).toBeVisible();
  });
}
