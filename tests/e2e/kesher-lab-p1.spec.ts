import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
test('breathing guide: start, pause, resume, reset and completion', async ({page})=>{
 await page.goto('/tools');
 await page.getByRole('link',{name:'לתרגול ויסות רגשי'}).click();
 await expect(page.locator('link[rel=canonical]')).toHaveAttribute('href','https://kesher.saharoni.com/tools/emotional-regulation');
 await page.clock.install();
 await page.getByRole('button',{name:'התחלת תרגול'}).click();
 await expect(page.getByRole('timer')).toHaveText('1:00');
 await page.clock.runFor(4000);
 await expect(page.getByRole('timer')).toHaveText('0:56');
 await expect(page.getByText('נשיפה עדינה',{exact:true})).toBeVisible();
 await page.getByRole('button',{name:'השהיה'}).click();
 await page.clock.runFor(3000);
 await expect(page.getByRole('timer')).toHaveText('0:56');
 await page.getByRole('button',{name:'המשך'}).click();
 await page.clock.runFor(56000);
 await expect(page.getByText('התרגול הסתיים. חזרו לנשימה טבעית.')).toBeVisible();
 await page.getByRole('button',{name:'עצירה ואיפוס'}).click();
 await expect(page.getByRole('timer')).toHaveText('1:00');
 await page.getByRole('combobox',{name:'משך התרגול'}).selectOption('120');
 await expect(page.getByRole('timer')).toHaveText('2:00');
});
test('family map: six published article links and keyboard selection',async ({page,request})=>{
 await page.goto('/tools/family-connections');
 await expect(page.locator('link[rel=canonical]')).toHaveAttribute('href','https://kesher.saharoni.com/tools/family-connections');
 const links=page.getByRole('link',{name:/למאמר על/});await expect(links).toHaveCount(6);
 for(const link of await links.all()){const href=await link.getAttribute('href');expect(href).toBeTruthy();expect((await request.get(href!)).ok()).toBeTruthy();}
 const button=page.getByRole('button',{name:'בחירה: יחסים בין אחים'});await button.focus();await page.keyboard.press('Space');await expect(button).toHaveAttribute('aria-pressed','true');
 await expect(page.getByRole('status').filter({hasText:'הנושא שנבחר:'})).toContainText('יחסים בין אחים');
 const results=await new AxeBuilder({page}).include('#main-content').withTags(['wcag2a','wcag2aa','wcag21aa']).analyze();
 expect(results.violations.filter(v=>v.impact==='critical'||v.impact==='serious')).toEqual([]);
});
test('P1 guides work without WebGL and default to static visual',async ({page})=>{
 await page.addInitScript(()=>{const original=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(this:HTMLCanvasElement,...args:Parameters<typeof original>){return String(args[0]).startsWith('webgl')?null:Reflect.apply(original,this,args);} as typeof original;});
 for(const slug of ['emotional-regulation','family-connections']){
  await page.goto('/tools/'+slug);const visual=page.getByTestId('lab-guide-visual');await expect(visual.locator('canvas')).toHaveCount(0);
  await visual.getByRole('button',{name:'הצגת המחשה בתלת־ממד'}).click();await expect(visual.getByRole('status')).toContainText('תלת־ממד אינו זמין');
 }
});
