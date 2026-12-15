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

test('service hero images decode and local intent is distinct', async ({ page }) => {
  for (const [path, heading] of [['/services/couples','ייעוץ זוגי'], ['/services/parenting','הדרכת הורים'], ['/services/mediation','גישור'], ['/parenting-guidance-ashdod','הדרכת הורים'], ['/services','ייעוץ זוגי']]) {
    await page.goto(path);
    await expect(page.getByRole('heading', {level: 1})).toContainText(heading);
    const image = page.locator('img[src="/images/shira-saharoni-about.webp"]').first();
    await expect(image).toHaveCount(1);
    // The two original service layouts intentionally hide large images on narrow screens.
    if (await image.isVisible()) await expect.poll(() => image.evaluate((img: HTMLImageElement) => img.complete && img.naturalWidth > 0)).toBeTruthy();
  }
});
test('hub content exists without JavaScript and is in sitemap', async ({browser, request}) => {
  const context = await browser.newContext({javaScriptEnabled: false});
  try {
    const page = await context.newPage();
    await page.goto('http://127.0.0.1:4173/services');
    await expect(page.getByRole('heading', {level: 1})).toContainText('ייעוץ זוגי');
    await expect(page.locator('main a[href="/services/parenting"]')).toBeVisible();
    const sitemap = await request.get('/sitemap.xml');
    expect(sitemap.ok()).toBeTruthy();
    expect(await sitemap.text()).toContain('<loc>https://kesher.saharoni.com/services</loc>');
  } finally { await context.close(); }
});

test('GEO service overview links to real FAQ and machine-readable index', async ({page, request}) => {
  await page.goto('/services');
  await expect(page.getByRole('heading', {name: 'מה ההבדל בין ייעוץ זוגי, הדרכת הורים וגישור?'})).toBeVisible();
  await expect(page.locator('main a[href="/faq/do-you-work-online"]')).toBeVisible();
  const response = await request.get('/llms.txt');
  expect(response.ok()).toBeTruthy();
  expect(await response.text()).toContain('https://kesher.saharoni.com/services)');
});

const compactServicePaths = ['/couples-counseling-after-infidelity', '/parenting-guidance-divorce', '/parenting-guidance-early-childhood', '/couples-adhd', '/couples-second-chapter'];
for (const path of compactServicePaths) {
  test(`compact landing has one layout and authentic sharing image: ${path}`, async ({ page }) => {
    await page.goto(path);
    await expect(page.locator('main')).toHaveCount(1);
    await expect(page.locator('#main-content')).toHaveCount(1);
    await expect(page.getByRole('heading', {level: 1})).toHaveCount(1);
    await expect(page.locator('footer').filter({has: page.locator('a[href="/services"]')})).toHaveCount(1);
    await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', 'https://kesher.saharoni.com' + path);
    await expect(page.locator('meta[property="og:image"]')).toHaveAttribute('content', 'https://kesher.saharoni.com/images/shira-saharoni-about.webp');
    await expect(page.locator('main a[href="/about"]').first()).toBeVisible();
  });
}
test('service and educational tool hubs link to each other', async ({page}) => {
  await page.goto('/services');
  await expect(page.locator('main a[href="/tools/conflict-cycle"]')).toBeVisible();
  await expect(page.locator('main a[href="/tools/emotional-regulation"]')).toBeVisible();
  await expect(page.locator('main a[href="/tools/family-connections"]')).toBeVisible();
  await page.goto('/tools');
  await expect(page.locator('main a[href="/services"]')).toBeVisible();
});

for (const [path, file, anchor] of [['/services/parenting','shira_revava.mp4','family-lecture'],['/parenting-adhd-ashdod','shira_mahut_ashdod.mp4','adhd-lecture']]) {
  test(`authentic lecture is opt-in and linked: ${path}`, async ({page, request}) => {
    await page.goto(path);
    const video = page.locator('main video[data-original-lecture]');
    await expect(video).toHaveCount(1);
    await expect(video).toHaveAttribute('preload','none');
    await expect(video).not.toHaveAttribute('autoplay');
    await expect(video.locator('source')).toHaveAttribute('src','/videos/'+file);
    const poster = await video.getAttribute('poster');
    expect(poster).toBeTruthy();
    expect((await request.get(poster!)).ok()).toBeTruthy();
    await expect(page.locator('main a[href="/lectures#'+anchor+'"]')).toBeVisible();
  });
}
test('lecture anchors and original media files resolve', async ({page, request}) => {
  await page.goto('/lectures');
  for (const id of ['adhd-lecture','family-lecture','couples-workshop']) await expect(page.locator('#'+id)).toHaveCount(1);
  for (const file of ['shira_mahut_ashdod.mp4','shira_revava.mp4']) {
    const response = await request.head('/videos/'+file);
    expect(response.ok()).toBeTruthy();
    expect(response.headers()['content-type']).toContain('video/mp4');
  }
});
