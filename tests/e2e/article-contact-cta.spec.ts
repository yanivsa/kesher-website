import { test, expect } from '@playwright/test';
import { createRequire } from 'node:module';

// Playwright runs in Node ESM, not through Vite's JSON import transform.
const require = createRequire(import.meta.url);
const { loadPosts } = require('../../scripts/load-posts.cjs') as {
  loadPosts: () => Array<{ id: string; title: string; excerpt: string }>;
};

test.describe('Article contact CTA', () => {
  test('is the final article conversion block and uses contextual parenting copy', async ({ page }) => {
    await page.goto('/blog/child-after-school-restraint-collapse');

    const cta = page.getByRole('region', { name: 'פנייה לשירה סהרוני' });
    await expect(cta).toBeVisible();
    await expect(cta.getByRole('heading', { name: 'זה פוגש משהו שקורה אצלכם?' })).toBeVisible();
    await expect(cta).toContainText('לילד ולמשפחה');
    await expect(cta.getByRole('link', { name: 'לקביעת פגישה עם שירה' })).toBeVisible();
    await expect(cta.getByRole('link', { name: 'לכתיבה לשירה בוואטסאפ' })).toBeVisible();

    const mainText = await page.locator('article').innerText();
    const contextualIndex = mainText.lastIndexOf('זה פוגש משהו שקורה אצלכם?');
    expect(contextualIndex).toBeGreaterThan(mainText.lastIndexOf('המאמר מספק מידע כללי'));
    expect(contextualIndex).toBeGreaterThan(mainText.lastIndexOf('צריכים עזרה עם הנושא הזה?'));
  });

  test('uses relocation-specific copy when the article is about relocation', async ({ page }) => {
    await page.goto('/blog/relocation-couple-conversations-before-moving');
    const cta = page.getByRole('region', { name: 'פנייה לשירה סהרוני' });
    await expect(cta).toContainText('המעבר');
    await expect(cta).toContainText('הקשר');
  });
});


test('search pilot renders approved candidate title and preserves canonical, body and navigation', async ({ page }) => {
  await page.goto('/blog/nighttime-potty-training');
  await expect(page.locator('h1')).toHaveText('גמילה מחיתולים בלילה: מתי הילד מוכן לישון בלי חיתול?');
  await expect(page).toHaveTitle('גמילה מחיתולים בלילה: מתי הילד מוכן לישון בלי חיתול? | שירה סהרוני');
  await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', 'https://kesher.saharoni.com/blog/nighttime-potty-training');
  const links = page.getByRole('region', { name: 'מאמרים נוספים בנושא' });
  for (const slug of ['potty-training-toddlers', 'potty-training-regression', 'potty-training-age-4']) {
    await expect(links.locator('a[href="/blog/' + slug + '"]')).toHaveCount(1);
  }
  await expect(page.locator('[data-kesher-article-body]')).not.toContainText('להעמקה בנושא');
  await expect(page.getByRole('region', { name: 'פנייה לשירה סהרוני' })).toHaveAttribute('data-analytics-location', 'article_bottom');
  await expect(page.locator('[data-analytics-location="article_sidebar"]')).toBeVisible();
});

test('pacifier and couple-closeness navigation links are reciprocal and unique', async ({ page }) => {
  const routes: Record<string, string[]> = {
    'pacifier-weaning': ['toddler-bed-transition', 'bedtime-battles-emotional-regulation'],
    'toddler-bed-transition': ['pacifier-weaning'],
    'bedtime-battles-emotional-regulation': ['pacifier-weaning'],
    '20-second-hug-relationship-stress': ['couples-communication-distance', 'exhausted-couple-communication'],
    'couples-communication-distance': ['20-second-hug-relationship-stress'],
    'exhausted-couple-communication': ['20-second-hug-relationship-stress'],
  };
  for (const [slug, targets] of Object.entries(routes)) {
    const response = await page.goto('/blog/' + slug);
    expect(response?.ok()).toBeTruthy();
    await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', 'https://kesher.saharoni.com/blog/' + slug);
    const region = page.getByRole('region', { name: 'מאמרים נוספים בנושא' });
    for (const target of targets) {
      await expect(region.locator('a[href="/blog/' + target + '"]')).toHaveCount(1);
    }
    await expect(region.locator('a[href="/blog/' + slug + '"]')).toHaveCount(0);
  }
});

test('prerendered SEO metadata matches the authoritative source for all six proposed snippet changes', async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false, baseURL: 'http://127.0.0.1:4173' });
  try {
    const page = await context.newPage();
    const publishedPosts = loadPosts();
    const pilotTitles: Record<string, string> = {
      'nighttime-potty-training': 'גמילה מחיתולים בלילה: מתי הילד מוכן לישון בלי חיתול?',
      'potty-training-regression': 'רגרסיה בגמילה מחיתולים: הילד כבר נגמל וחזר לפספס?',
    };
    for (const slug of ['nighttime-potty-training', 'potty-training-age-3-problems', 'potty-training-regression', 'first-grade-readiness', 'stop-keeping-score-relationship', 'pacifier-weaning']) {
      const source = publishedPosts.find((post) => post.id === slug);
      if (!source) throw new Error('Missing authoritative post: ' + slug);
      if (pilotTitles[slug]) expect(source.title).toBe(pilotTitles[slug]);
      const response = await page.goto('/blog/' + slug);
      expect(response?.ok()).toBeTruthy();
      const title = source.title.includes('שירה סהרוני') ? source.title : source.title + ' | שירה סהרוני';
      await expect(page).toHaveTitle(title);
      await expect(page.locator('h1')).toHaveText(source.title);
      for (const selector of ['meta[name="description"]', 'meta[property="og:description"]', 'meta[name="twitter:description"]']) {
        await expect(page.locator(selector)).toHaveAttribute('content', source.excerpt);
      }
      for (const selector of ['meta[property="og:title"]', 'meta[name="twitter:title"]']) {
        await expect(page.locator(selector)).toHaveAttribute('content', title);
      }
      await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', 'https://kesher.saharoni.com/blog/' + slug);
    }
  } finally {
    await context.close();
  }
});
