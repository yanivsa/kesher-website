import { expect, test } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

const paths: Array<[string,string[]]> = [
  ['/services/parenting', ['/blog/productive-failure-parents-learning-resilience','/blog/ai-homework-independent-learning','/blog/exam-anxiety-children-coping-tools','/blog/bedtime-delay-tactics-parenting-boundaries','/blog/child-quitting-sports-when-to-insist','/blog/black-friday-kids-shopping-boundaries','/blog/children-curiosity-learning-through-discovery', '/blog/guidance-75a5ccf5-189','/blog/child-photo-consent-sharenting-family-privacy']],
  ['/services/gifted-parenting',['/blog/hanukkah-gifted-children-curiosity-without-pressure']],
  ['/services/couples',['/tools/conflict-cycle','/tools/couple-balance','/blog/returning-to-routine-after-infidelity','/blog/couples-longing-novelty-shared-routine','/blog/silent-treatment-emotional-distance-repair','/blog/parents-financial-help-couples-boundaries']],
  ['/parenting-guidance-early-childhood',['/blog/pacifier-weaning-age-four','/blog/picky-eating-children-calm-mealtimes']],
  ['/blog/good-income-negative-balance',['/blog/income-expense-gap-first-steps']],
  ['/blog/income-expense-gap-first-steps',['/blog/planning-budget-new-baby']],
  ['/blog/child-purchase-demands-boundaries',['/blog/black-friday-kids-shopping-boundaries']],
  ['/blog/relationship-code-7500',['/tools/conflict-cycle','/blog/silent-treatment-emotional-distance-repair']],
  ['/tools/conflict-cycle',['/blog/relationship-code-7500','/tools/couple-balance']],
  ['/tools/couple-balance',['/blog/marital-satisfaction-choosing-your-partner','/blog/returning-to-routine-after-infidelity']],
  ['/faq/parent-guidance-adhd-child',['/blog/adhd-demand-avoidance-parenting']],
  ['/services/mediation',['/blog/family-mediation-clear-agreements']],
  ['/couples-mediation-ashdod',['/services/mediation']],
  ['/blog/family-mediation-clear-agreements',['/blog/family-mediation-safety-screening-readiness','/services/mediation']],
  ['/blog/exam-anxiety-children-coping-tools',['/services/parenting','/blog/productive-failure-parents-learning-resilience']],
  ['/blog/guidance-75a5ccf5-189',['/services/parenting','/blog/bedtime-delay-tactics-parenting-boundaries']],
];

test.beforeEach(async ({page}) => {
  await page.route('**/*', route => ['localhost','127.0.0.1'].includes(new URL(route.request().url()).hostname) ? route.continue() : route.abort());
});
test.describe('targeted crawlable resources',()=>{
  test.use({javaScriptEnabled:false});
  for(const [source, destinations] of paths){
    test(source+' has useful static contextual links',async({page,request})=>{
      expect((await page.goto(source))?.status()).toBe(200);
      for(const destination of destinations){
        await expect(page.locator('main a[href="'+destination+'"]').first()).toBeVisible();
        expect((await request.get(destination)).ok()).toBeTruthy();
      }
    });
  }
  test('original YNR publication is cited without implying accreditation',async({page})=>{
    await page.goto('/about');
    const a=page.locator('main a[href="https://www.ynrcollege.org/Downloads/KS/85/Issue85.pdf#page=23"]');
    await expect(a).toBeVisible();
    await expect(a.locator('..')).toContainText('ולא תעודת הסמכה');
    await page.goto('/services/late-singleness');
    await expect(page.locator('main a[href="https://www.ynrcollege.org/Downloads/KS/85/Issue85.pdf#page=23"]')).toBeVisible();
  });
});
for(const source of ['/tools/conflict-cycle','/tools/couple-balance','/services/parenting','/about']){
  test(source+' preserves mobile/desktop accessibility and overflow',async({page})=>{
    await page.goto(source);
    await expect(page.locator('h1')).toHaveCount(1);
    const a=await new AxeBuilder({page}).analyze();
    expect(a.violations.filter(v=>['critical','serious'].includes(v.impact||''))).toEqual([]);
    expect(await page.evaluate(()=>document.documentElement.scrollWidth-document.documentElement.clientWidth)).toBeLessThanOrEqual(1);
  });
}

test('local mediation focuses on voluntary agreements and preserves price and canonical', async ({page}) => {
  await page.goto('/couples-mediation-ashdod');
  await expect(page.locator('h1')).toContainText('גישור זוגי באשדוד');
  await expect(page.locator('h1')).not.toContainText(/גירושין|פרידה/);
  await expect(page.locator('link[rel=canonical]')).toHaveAttribute('href','https://kesher.saharoni.com/couples-mediation-ashdod');
  await expect(page.locator('main')).toContainText('לא מדובר בייעוץ משפטי');
  await expect(page.locator('main')).toContainText('500');
  await expect(page.locator('main')).toContainText('50 דקות');
  await expect(page.locator('main a[href="/services/mediation"]').first()).toBeVisible();
  const scripts = await page.locator('script[type="application/ld+json"]').allTextContents();
  expect(scripts.join(' ')).toContain('Couples Mediation');
  expect(scripts.join(' ')).not.toContain('Reconciliation Agreement');
});


test.describe('expanded GEO service intent', () => {
  test.use({ javaScriptEnabled: false });
  test('online couples selection checklist is rendered with the professional background link', async ({page}) => {
    await page.goto('/services/couples');
    await expect(page.getByRole('heading', {name: 'מה כדאי לבדוק לפני שבוחרים יועצת זוגית אונליין?'})).toBeVisible();
    await expect(page.getByRole('link', {name: 'עמוד אודות', exact: true})).toHaveAttribute('href', '/about');
  });
  test('ADHD page provides escalation guidance and verified price without JavaScript', async ({page}) => {
    await page.goto('/parenting-adhd-ashdod');
    await expect(page.locator('h1')).toContainText('ADHD והתפרצויות זעם');
    await expect(page.getByRole('heading', {name: 'מה עושים כשהילד מתפרץ?'})).toBeVisible();
    await expect(page.getByRole('heading', {name: 'מתי צריך הערכה מקצועית נוספת?'})).toBeVisible();
    const details = page.locator('details').filter({hasText: 'כמה זמן נמשכת פגישת הדרכת הורים ומה עלותה?'});
    await details.locator('summary').click();
    await expect(details).toContainText('500 ₪ כולל מע״מ');
    await expect(details).toContainText('50 דקות');
  });
});


for (const path of ['/parenting-guidance-gan-yavne-shfela', '/highly-sensitive-child-parenting']) {
  test.describe(path + ' static service acceptance', () => {
    test.use({javaScriptEnabled:false});
    test('canonical, matching FAQ schema, booking links and sitemap', async ({page, request}) => {
      expect((await page.goto(path))?.status()).toBe(200);
      await expect(page.locator('h1')).toHaveCount(1);
      await expect(page.locator('h1 + h2')).toContainText('בקצרה');
      await expect(page.locator('link[rel=canonical]')).toHaveAttribute('href','https://kesher.saharoni.com'+path);
      await expect(page.locator('main a[href="/appointment"]').first()).toBeVisible();
      await expect(page.locator('main a[href^="https://wa.me/972502763802"]').first()).toBeVisible();
      await expect(page.locator('main a[href="tel:0502763802"]').first()).toBeVisible();
      const scripts = await page.locator('script[type="application/ld+json"]').allTextContents();
      const faq = scripts.flatMap(raw => { const parsed = JSON.parse(raw); return parsed['@graph'] || [parsed]; }).find(node => node['@type'] === 'FAQPage');
      expect(faq.mainEntity).toHaveLength(5);
      for (const item of faq.mainEntity) {
        const d = page.locator('main details').filter({has: page.locator('summary').filter({hasText:item.name})});
        await expect(d).toHaveCount(1);
        await d.locator('summary').click();
        await expect(d.locator('p')).toHaveText(item.acceptedAnswer.text);
      }
      expect(await (await request.get('/sitemap.xml')).text()).toContain('https://kesher.saharoni.com'+path);
      expect(await (await request.get('/llms-full.txt')).text()).toContain('https://kesher.saharoni.com'+path);
    });
  });
  test(path+' has no serious accessibility or overflow issues',async({page})=>{
    await page.goto(path);
    const results=await new AxeBuilder({page}).analyze();
    expect(results.violations.filter(v=>['critical','serious'].includes(v.impact||''))).toEqual([]);
    expect(await page.evaluate(()=>document.documentElement.scrollWidth-document.documentElement.clientWidth)).toBeLessThanOrEqual(1);
  });
}
for(const path of ['/services/parenting','/parenting-guidance-ashdod']){
  test(path+' links to both parenting intent pages',async({page})=>{
    await page.goto(path);
    for(const href of ['/parenting-guidance-gan-yavne-shfela','/highly-sensitive-child-parenting']) await expect(page.locator('main a[href="'+href+'"]').first()).toBeVisible();
  });
}
