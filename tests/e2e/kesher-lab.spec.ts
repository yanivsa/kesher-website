import { test, expect } from '@playwright/test';
test('Lab hub and simulator: five scenarios, static fallback, navigation and canonical', async ({ page }) => {
  const response = await page.goto('/tools');
  expect(response?.status()).toBe(200);
  await page.getByRole('link', { name: 'לתרגול מעגל המריבות' }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('איך שוברים את מעגל המריבות?');
  await expect(page.locator('link[rel=canonical]')).toHaveAttribute('href','https://kesher.saharoni.com/tools/conflict-cycle');
  for (let i=0; i<5; i++) {
    const next = page.getByRole('button',{name: i===4 ? 'סיום התרגול' : 'לתרחיש הבא'});
    await expect(next).toBeDisabled();
    await page.getByRole('radio').first().check();
    await expect(page.getByText('ניסוח אפשרי:')).toBeVisible();
    await next.click();
    await expect(page.getByRole('heading',{name:i===4 ? 'סיימתם את התרגול' : new RegExp('תרחיש '+(i+2)+' מתוך')})).toBeFocused();
  }
  await page.getByRole('button',{name:'התחלה מחדש'}).click();
  await expect(page.getByRole('radio')).toHaveCount(3);
  await expect(page.getByTestId('lab-visual').locator('canvas')).toHaveCount(0);
});
test('exercise remains usable with WebGL disabled', async ({ page }) => {
  await page.addInitScript(() => {
    const original = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, ...args: Parameters<typeof original>) {
      if (String(args[0]).startsWith('webgl')) return null;
      return Reflect.apply(original,this,args);
    } as typeof original;
  });
  await page.goto('/tools/conflict-cycle');
  await page.getByRole('button',{name:'הצגת המחשה בתלת־ממד'}).click();
  await expect(page.getByText('תלת־ממד אינו זמין במכשיר זה.',{exact:false})).toBeVisible();
  await page.getByRole('radio').first().check();
  await expect(page.getByRole('button',{name:'לתרחיש הבא'})).toBeEnabled();
});
test('no JavaScript: prerendered educational content and canonical', async ({ browser }) => {
  const context = await browser.newContext({javaScriptEnabled:false});
  const page = await context.newPage();
  await page.goto('http://127.0.0.1:4173/tools/conflict-cycle');
  await expect(page.getByRole('heading',{level:1})).toHaveText('איך שוברים את מעגל המריבות?');
  await page.getByText('כל חמשת התרחישים והצעות לשיחה (גם בלי תלת־ממד)').click();
  await expect(page.getByRole('heading',{name:'ריחוק רגשי'})).toBeVisible();
  await context.close();
});

test('3D is opt-in and the visual can be disabled without losing the answer', async ({ page }) => {
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.goto('/tools/conflict-cycle');
  const visual = page.getByTestId('lab-visual');
  await expect(visual.locator('canvas')).toHaveCount(0);
  await page.getByRole('radio').first().check();
  const hasWebGL = await page.evaluate(() => {
    try { const gl = document.createElement('canvas').getContext('webgl2'); if (!gl) return false; gl.getExtension('WEBGL_lose_context')?.loseContext(); return true; } catch { return false; }
  });
  await page.getByRole('button',{name:'הצגת המחשה בתלת־ממד'}).click();
  if (hasWebGL) {
    await expect(visual.locator('canvas')).toBeVisible({timeout:15000});
    await page.getByRole('button',{name:'חזרה להמחשה רגילה'}).click();
    await expect(visual.locator('canvas')).toHaveCount(0);
  } else {
    await expect(visual.getByRole('status')).toContainText('תלת־ממד אינו זמין');
  }
  await expect(page.getByRole('radio').first()).toBeChecked();
  await expect(page.getByText('ניסוח אפשרי:')).toBeVisible();
});
